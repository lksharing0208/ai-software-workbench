# AI Software Workbench

统一的多客户端 AI 软件研发工作台。通用研发 Skills 只维护一份；垂直领域通过 Adapter、领域 Skills、参考知识、模板和脚本扩展。ChatGPT、Claude、Codex、Gemini 与 Antigravity 使用各自适配入口，不把模型、客户端和 Skill 混为一层。

## 从一个任务开始
1. 选择 clients/README.md 中的客户端入口。
2. 在目标业务仓库登记 projects/adapter-template.md，核对真实仓库、基线、模块、项目规则和执行权限。
3. 在自然语言中指定 HYBRID、GPT_FULL 或 GEMINI_FULL；未指定时沿用项目配置/任务检查点中的模式。
4. 通过 skills/ai-rd-workflow 按意图加载一个主 Skill，跨阶段任务按 docs/通用 Skills 链路实施规范.md 推进。
5. 只有项目 Adapter 声明的领域才加载 verticals/<domain>/。
6. 跨客户端任务状态统一落在编排仓库 handoffs/<TASK_ID>/；业务 Specs、源码和真实验证证据仍归各自业务仓库。按《网页端与客户端协同接力规范》完成 SHA 核验和接力。

## 目录
| 目录 | 职责 |
|---|---|
| skills/ | 18 个通用研发 Skills，唯一通用源 |
| verticals/ | 金融、职达、法律、写作、短剧等领域包 |
| clients/ | ChatGPT、Claude、Codex、Gemini、Antigravity 客户端适配 |
| projects/ | 业务项目 Adapter 模板 |
| templates/ | 通用需求、任务、检查点、Review、Worker 和发布模板 |
| docs/ | 权威规范、垂直领域方案、教程、运行手册与治理记录 |
| scripts/ | Skills 校验与客户端/领域包打包 |
| notices/ | 迁移素材的许可与归属声明 |
| .codex/agents/ | Codex 原生子 Agent 薄角色配置，委托根级 Skills 执行 |
| .claude-plugin/ | Claude Code 插件入口 |
| .github/ | Issue 与 PR 模板 |

## 当前垂直领域
- Finance：12 个生产级金融专业 Skills。
- Zhida：项目适配与通用 Skills 映射。
- Legal、Writing、Short Drama：各自专业工作流。
Programming 由通用研发 Skills 覆盖，不再维护第二套 programming 插件。

## 校验与打包
~~~bash
python3 scripts/validate_skills.py
python3 scripts/package_clients.py
~~~
生成物写入本地 dist/，不提交到仓库。本工作台不默认执行 CI/CD、发布或生产操作。

## 文档入口
- [文档中心](docs/README.md)
- [通用 Skills 链路实施规范](docs/通用%20Skills%20链路实施规范.md)
- [垂直领域生产级 Skills 方案](docs/垂直领域生产级%20Skills%20方案.md)
- [通用 Skills 生成垂直领域教程](docs/通用%20Skills%20生成垂直领域教程.md)
- [AI 金融投资研发助手自动化全链路实施升级计划](docs/AI%20金融投资研发助手%20—%20自动化全链路实施升级计划.md)
- [工作台运行与项目接入手册](docs/工作台运行与项目接入手册.md)
- [网页端与客户端协同接力规范](docs/网页端与客户端协同接力规范.md)
- [工作台治理与复盘记录](docs/工作台治理与复盘记录.md)
- [多引擎多终端自动化研发执行架构方案](docs/多引擎多终端自动化研发执行架构方案.md)
- [多引擎多终端自动化研发实施计划](docs/多引擎多终端自动化研发实施计划.md)

- [AI金融自动化研发独立插件]( clients/chatgpt/ai-finance-investment-automation-rd/README.md)
