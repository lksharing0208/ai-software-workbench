from __future__ import annotations

import ctypes
import os
import signal
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence

from runtime.security.sandbox import MacOSSandboxProbe, SandboxCapability, require_sandbox


DANGEROUS_ARGUMENTS = frozenset({
    "--dangerously-bypass-approvals-and-sandbox",
    "--dangerously-skip-permissions",
    "--yolo",
    "--full-auto",
    "--sandbox=danger-full-access",
})


class ExecutionBlocked(RuntimeError):
    pass


@dataclass(frozen=True)
class ExecutionSpec:
    argv: Sequence[str]
    cwd: Path
    workspace_root: Path
    timeout_seconds: float
    operation: str
    sandbox: Optional[SandboxCapability] = None
    pass_env: Sequence[str] = ()
    extra_env: Optional[Mapping[str, str]] = None
    terminate_grace_seconds: float = 3.0
    lease_check: Optional[Callable[[], None]] = None
    lease_poll_interval: float = 0.2
    project_root: Optional[Path] = None
    deny_read_paths: Sequence[Path] = ()
    require_os_wrap: bool = False
    max_output_bytes: int = 4 * 1024 * 1024


@dataclass(frozen=True)
class ExecutionResult:
    argv: tuple[str, ...]
    exit_code: Optional[int]
    stdout: str
    stderr: str
    duration_seconds: float
    timed_out: bool
    process_tree_terminated: bool


def _validate_argv(argv: Sequence[str]) -> None:
    if not argv or any(not isinstance(item, str) or not item or "\x00" in item for item in argv):
        raise ExecutionBlocked("Command must be a non-empty argv array without NUL bytes.")
    for item in argv:
        if item in DANGEROUS_ARGUMENTS or any(item.startswith(flag + "=") for flag in DANGEROUS_ARGUMENTS):
            raise ExecutionBlocked("Dangerous permission-bypass arguments are prohibited.")
    if any(item == "--sandbox" and index + 1 < len(argv) and argv[index + 1] == "danger-full-access"
           for index, item in enumerate(argv)):
        raise ExecutionBlocked("danger-full-access sandbox mode is prohibited.")


def _safe_environment(pass_env: Sequence[str], extra_env: Optional[Mapping[str, str]]) -> dict[str, str]:
    base_names = {
        "PATH", "HOME", "USERPROFILE", "SYSTEMROOT", "WINDIR", "TEMP", "TMP",
        "APPDATA", "LOCALAPPDATA", "LANG", "LC_ALL", "TERM", "CODEX_HOME",
        "GEMINI_CLI_HOME", "XDG_CONFIG_HOME",
    }
    allowed = base_names | set(pass_env)
    env = {key: value for key, value in os.environ.items() if key in allowed}
    for key, value in (extra_env or {}).items():
        if key not in set(pass_env):
            raise ExecutionBlocked("Only explicitly passed environment variables may be overridden: " + key)
        env[key] = value
    return env


def _within_workspace(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (OSError, ValueError):
        return False


class _WindowsJobObject:
    """Owns the process tree; KILL_ON_JOB_CLOSE prevents child processes escaping a timed-out run."""

    def __init__(self) -> None:
        if os.name != "nt":
            raise ExecutionBlocked("Windows Job Object is only available on Windows.")
        from ctypes import wintypes

        class BasicLimitInformation(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_longlong),
                ("PerJobUserTimeLimit", ctypes.c_longlong),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class IoCounters(ctypes.Structure):
            _fields_ = [
                ("ReadOperationCount", ctypes.c_ulonglong),
                ("WriteOperationCount", ctypes.c_ulonglong),
                ("OtherOperationCount", ctypes.c_ulonglong),
                ("ReadTransferCount", ctypes.c_ulonglong),
                ("WriteTransferCount", ctypes.c_ulonglong),
                ("OtherTransferCount", ctypes.c_ulonglong),
            ]

        class ExtendedLimitInformation(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", BasicLimitInformation),
                ("IoInfo", IoCounters),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
        self._kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        self._kernel32.SetInformationJobObject.argtypes = [
            wintypes.HANDLE, wintypes.INT, wintypes.LPVOID, wintypes.DWORD,
        ]
        self._kernel32.SetInformationJobObject.restype = wintypes.BOOL
        self._kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        self._kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
        self._kernel32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        self._kernel32.TerminateJobObject.restype = wintypes.BOOL
        self._kernel32.ResumeThread.argtypes = [wintypes.HANDLE]
        self._kernel32.ResumeThread.restype = wintypes.DWORD
        self._kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        self._kernel32.CloseHandle.restype = wintypes.BOOL
        self._kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
        self._kernel32.TerminateProcess.restype = wintypes.BOOL
        self._handle = self._kernel32.CreateJobObjectW(None, None)
        if not self._handle:
            raise OSError(ctypes.get_last_error(), "CreateJobObjectW failed")
        info = ExtendedLimitInformation()
        info.BasicLimitInformation.LimitFlags = 0x00002000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self._kernel32.SetInformationJobObject(
            self._handle, 9, ctypes.byref(info), ctypes.sizeof(info)
        ):
            error = ctypes.get_last_error()
            self.close()
            raise OSError(error, "SetInformationJobObject failed")

    def assign_and_resume(self, proc: subprocess.Popen) -> None:
        from ctypes import wintypes

        process_handle = wintypes.HANDLE(int(proc._handle))
        if not self._kernel32.AssignProcessToJobObject(self._handle, process_handle):
            error = ctypes.get_last_error()
            self._kernel32.TerminateProcess(process_handle, 1)
            proc.wait()
            self.close()
            raise ExecutionBlocked("Could not attach CLI process to a kill-on-close Job Object: " + str(error))
        thread = getattr(proc, "_thread", None)
        if thread is None:
            self.terminate()
            proc.wait()
            self.close()
            raise ExecutionBlocked("Windows process thread handle is unavailable; refusing unmanaged execution.")
        if self._kernel32.ResumeThread(wintypes.HANDLE(int(thread))) == 0xFFFFFFFF:
            error = ctypes.get_last_error()
            self.terminate()
            proc.wait()
            self.close()
            raise ExecutionBlocked("Could not resume sandbox-managed CLI process: " + str(error))

    def terminate(self) -> bool:
        return bool(self._kernel32.TerminateJobObject(self._handle, 1))

    def close(self) -> bool:
        if not getattr(self, "_handle", None):
            return True
        handle = self._handle
        self._handle = None
        return bool(self._kernel32.CloseHandle(handle))


class ProcessSupervisor:
    """No shell interpolation; every managed model process requires a verified sandbox."""

    def run(self, spec: ExecutionSpec) -> ExecutionResult:
        _validate_argv(spec.argv)
        if spec.timeout_seconds <= 0 or spec.timeout_seconds > 7200:
            raise ExecutionBlocked("Execution timeout must be between 0 and 7200 seconds.")
        cwd = spec.cwd.resolve()
        root = spec.workspace_root.resolve()
        if not cwd.is_dir() or not _within_workspace(cwd, root):
            raise ExecutionBlocked("Process cwd must be an existing directory inside the approved worktree.")
        cap = require_sandbox(spec.sandbox, root, spec.operation)
        launch_argv = list(spec.argv)
        if cap.provider == "macos-seatbelt":
            argv0 = Path(launch_argv[0])
            # Reject caller-supplied /usr/bin/sandbox-exec pre-wrapping so callers cannot
            # smuggle a permissive Seatbelt profile (CR-04-R2). Always wrap with our
            # authoritative profile instead.
            try:
                is_system_sandbox = argv0.resolve() == Path("/usr/bin/sandbox-exec").resolve()
            except OSError:
                is_system_sandbox = False
            if is_system_sandbox:
                raise ExecutionBlocked(
                    "Callers must not pre-wrap commands with /usr/bin/sandbox-exec; "
                    "ProcessSupervisor applies the authoritative Seatbelt profile."
                )
            launch_argv = list(
                MacOSSandboxProbe.wrap_command(
                    launch_argv,
                    root,
                    deny_read_paths=spec.deny_read_paths,
                    project_root=spec.project_root,
                )
            )
        elif spec.require_os_wrap:
            raise ExecutionBlocked(
                f"Production OS sandbox wrapping is unavailable for sandbox provider: {cap.provider}"
            )

        env = _safe_environment(spec.pass_env, spec.extra_env)
        creationflags = 0
        popen_options = {}
        job = None
        if os.name == "nt":
            job = _WindowsJobObject()
            creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | 0x00000004  # CREATE_SUSPENDED
        else:
            popen_options["start_new_session"] = True

        started = time.monotonic()
        try:
            proc = subprocess.Popen(
                launch_argv,
                cwd=str(cwd),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                shell=False,
                creationflags=creationflags,
                **popen_options,
            )
        except BaseException:
            if job is not None:
                job.close()
            raise

        if job is not None:
            job.assign_and_resume(proc)

        timed_out = False
        tree_terminated = False
        lease_lost_error: Optional[BaseException] = None
        try:
            if spec.lease_check is None:
                try:
                    stdout, stderr = proc.communicate(timeout=spec.timeout_seconds)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    tree_terminated = self._terminate_tree(proc, spec.terminate_grace_seconds, job)
                    try:
                        stdout, stderr = proc.communicate(timeout=spec.terminate_grace_seconds)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        stdout, stderr = proc.communicate()
                        tree_terminated = False
            else:
                # Drain stdout/stderr concurrently on daemon threads so children writing
                # >64KB never deadlock on OS pipe buffers while polling lease_check (SR-06).
                out_chunks: list[str] = []
                err_chunks: list[str] = []

                def _drain(stream, sink: list[str], limit: int) -> None:
                    total = 0
                    try:
                        while True:
                            chunk = stream.read(8192)
                            if not chunk:
                                break
                            if total < limit:
                                take = chunk[: limit - total]
                                sink.append(take)
                                total += len(take)
                    except OSError:
                        pass

                t_out = threading.Thread(
                    target=_drain, args=(proc.stdout, out_chunks, spec.max_output_bytes), daemon=True
                )
                t_err = threading.Thread(
                    target=_drain, args=(proc.stderr, err_chunks, spec.max_output_bytes), daemon=True
                )
                t_out.start()
                t_err.start()

                deadline = started + spec.timeout_seconds
                poll_step = max(0.05, min(spec.lease_poll_interval, 1.0))
                while proc.poll() is None:
                    try:
                        spec.lease_check()
                    except BaseException as exc:
                        lease_lost_error = exc
                        tree_terminated = self._terminate_tree(proc, spec.terminate_grace_seconds, job)
                        break
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        timed_out = True
                        tree_terminated = self._terminate_tree(proc, spec.terminate_grace_seconds, job)
                        break
                    try:
                        proc.wait(timeout=min(poll_step, remaining))
                    except subprocess.TimeoutExpired:
                        continue
                try:
                    proc.wait(timeout=spec.terminate_grace_seconds)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                    tree_terminated = False
                t_out.join(timeout=spec.terminate_grace_seconds)
                t_err.join(timeout=spec.terminate_grace_seconds)
                for pipe in (proc.stdout, proc.stderr):
                    if pipe is not None:
                        try:
                            pipe.close()
                        except OSError:
                            pass
                stdout = "".join(out_chunks)
                stderr = "".join(err_chunks)
                if lease_lost_error is not None:
                    raise ExecutionBlocked(
                        f"Writer lease lost during execution (tree_terminated={tree_terminated}): {lease_lost_error}"
                    ) from lease_lost_error
            if not timed_out:
                if os.name == "nt":
                    # Closing a KILL_ON_JOB_CLOSE job terminates any descendants left after the leader exits.
                    tree_terminated = job.close() if job is not None else False
                    job = None
                else:
                    tree_terminated = self._terminate_tree(proc, spec.terminate_grace_seconds, None)
            return ExecutionResult(
                argv=tuple(spec.argv),
                exit_code=proc.returncode,
                stdout=stdout,
                stderr=stderr,
                duration_seconds=time.monotonic() - started,
                timed_out=timed_out,
                process_tree_terminated=tree_terminated,
            )
        finally:
            for pipe in (proc.stdout, proc.stderr):
                if pipe is not None and not pipe.closed:
                    try:
                        pipe.close()
                    except OSError:
                        pass
            if job is not None:
                job.close()

    @staticmethod
    def _terminate_tree(
        proc: subprocess.Popen,
        grace_seconds: float,
        job: Optional[_WindowsJobObject],
    ) -> bool:
        if os.name == "nt":
            if job is None:
                return False
            terminated = job.terminate()
            try:
                proc.wait(timeout=grace_seconds)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                return False
            closed = job.close()
            return terminated and closed

        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            return True
        except OSError:
            proc.kill()
            return False
        try:
            proc.wait(timeout=grace_seconds)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                return True
            except OSError:
                proc.kill()
                return False
        try:
            os.killpg(proc.pid, 0)
            os.killpg(proc.pid, signal.SIGKILL)
            try:
                proc.wait(timeout=grace_seconds)
            except subprocess.TimeoutExpired:
                return False
            try:
                os.killpg(proc.pid, 0)
                return False
            except ProcessLookupError:
                return True
        except ProcessLookupError:
            return True
        except OSError:
            return False
