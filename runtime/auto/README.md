# 全自动研发轨道（Track B）

依赖 Python 3.9+（运行时以 3.11 验证）、`requirements.txt`、Git、已登录的 Codex 与 Antigravity（`agy`）CLI。在工作台根目录执行 `python3 -m runtime.auto.runner --help`。控制端加载 [auto-rd Skill](skills/auto-rd/SKILL.md)。在工作台根执行 `mkdir -p .agents/skills && ln -s ../../runtime/auto/skills/auto-rd .agents/skills/auto-rd` 即可供支持仓库 Skills 的 Codex 会话发现；三个快捷入口模板位于 `.codex/prompts/`（`/plan`、`/goal`、`/refine`）。

## 1. 快速接入与门禁隔离

1. 复制 `runtime/auto/examples/` 下对应模板到业务编排仓根目录 `auto-track.config.json`，核实各仓 `path`、`url`、`branch`、`allow` 白名单前缀与 0 Token `gates` 校验命令。
2. 支持三种确定性门禁后端（`gate_backend`）：
   - `local-isolated`（跨 Windows / macOS / Linux 默认即用）：将暂存树导出至无主机凭证的临时目录运行，强制 `DATABASE_URL=sqlite:///:memory:`，支持通过 `readonly_deps`（如 `.venv`、`node_modules`）只读软链复用本地测试工具链并硬拦截高危命令。
   - `macos-seatbelt`：使用 macOS `sandbox-exec` 限制写入仅限临时沙箱目录并封禁网络与 `$HOME` 凭证。
   - `docker`：绑定不可变离线镜像摘要（`image@sha256:...`），启用 `--network=none --read-only --cap-drop=ALL`。
3. 本地客户端最小权限模板见 `clients/antigravity/settings.example.json`；Runner 无头调用专用隔离配置位于 `runtime/auto/agy-headless.settings.json` 与 `agy-implement.settings.json`，所有 `agy` 调用自动附加 `--disable-slash-commands`。

## 2. 风险分级路由与成本治理（NFR-03）

严格对齐《多模型路由与成本控制规范》与 PRD NFR-03：
- **L1（单文件/单测/微调）**：`Astra Medium` 设计 → `Neon Medium` 异构评审 → `Hydrogen Medium` 编码 → `Astra Medium` 盲审（首轮高成本档调用占比 **0%**）。
- **L2（常规多文件开发）**：`Astra Medium` 设计 → `Carbon High` 异构盲审 → `Orchestrator` 编码（无独立 slug 时自动受控回退 `Neon`）→ `Astra Medium` 盲审（首轮高成本档占比 **25%**）。
- **L3（核心/高风险逻辑）**：`Astra High` 设计 → `Carbon High` 异构盲审 → `Neon High` 编码 → `Astra Extra High` 盲审。
- **阶梯救援与跨引擎盲审兜底**：门禁同错连续复现自动触发 `Astra Extra High` 异构诊断；当单一 Codex 模型参与了救援或裁定且无备用 Codex 模型时，盲审自动回退至未参与编码的独立 `AGY Carbon/Neon (High, --mode=plan)`，杜绝自锁死。

## 3. 分支安全与交付

所有自动提交严格通过 `update-ref` CAS 写入独立特性分支 `auto/<TASK_ID>`，严禁写入或自动合并 `main`，且不触碰 Track A 的 `handoffs/ACTIVE_TASK.json`。每次运行结束在终端与 `handoffs/<TASK_ID>/delivery-brief.md` 输出四段式《交付与审阅简报》，所有 AI 自主拍板全量留痕于 `auto-decisions.md`，可通过 `/refine <TASK_ID> "..."` 随时增量修正。
