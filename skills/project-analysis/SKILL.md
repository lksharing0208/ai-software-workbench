---
name: project-analysis
description: 理解真实仓库、模块边界、调用链、项目规范，或基于证据调查 Bug 根因和技术未知项时使用。
---

# Project Analysis

1. 读取 README、AGENTS.md、贡献规范和目标项目 Adapter。
2. 核对分支、HEAD、工作区状态、构建文件、目录和入口。
3. 定位相关 API/Controller、Service、Domain、Repository/Mapper、UI 组件和调用方。
4. 按需读取 DDL、配置、SQL、消息、缓存、外部服务和测试。
5. 只沿受影响调用链扩展，直到关键行为可确认。

## Bug 调查模式
1. 记录实际行为、预期行为、复现步骤、环境、时间线和完整错误证据（先脱敏）。
2. 梳理调用链并列出可区分的根因假设。
3. 先选择只读、低风险验证；证据不足时不改代码、不把猜测写成根因。
4. 根因确认后交给 code-implementation 做最小修复，再用 test-design 设计回归。
5. 输出根因置信度、证据、触发条件、修复建议和未验证项。

输出技术栈、模块摘要、关键入口/调用链、路径与符号、项目规范、事实标签、风险和唯一 next_action。不得把代码阅读说成测试执行。
