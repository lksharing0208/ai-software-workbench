# 项目 Adapter 模板

在目标业务仓库登记。路径必须在当前基线提交可定位；没有证据的字段写 UNKNOWN，不猜目录。

## 项目标识
- project_id：
- project_name：
- vertical_domain（可选）：finance / zhida / legal / writing / short-drama / custom
- default_workflow_mode：HYBRID / GPT_FULL / GEMINI_FULL
- repositories、默认分支、模块与负责人：

## 工程事实
- README / AGENTS / 工程规范：
- 技术栈与版本：
- 源码入口、构建入口、测试入口：
- 模块图、调用方/提供方、数据所有者：
- API / Schema / DDL / 事件契约：
- 任务根、归档根和文档根：

## 领域能力
- enabled_domain_pack：
- domain_source_of_truth：
- enabled_domain_skills：
- domain_rules / references：
- 禁止跨领域复用的规则：

## 模型与客户端
- 可用客户端：
- 实际可选模型及思考档位：
- 执行模型/审查模型候选：
- 不同模型独立性如何核验：
- 不可用时的接力/暂停策略：

## 执行权限
- read_source：
- write_files / allowlist：
- build / test：
- service_start / http / rpc / mcp：
- database_read / test_data_write：
- production_write / account_or_funds_write / trading：
- git_commit / git_push / merge / cicd / deploy：

## 验收与质量
- 需求/业务验收负责人：
- 测试命令与环境：
- 质量门禁：
- 回滚、审计、监控：
- 已确认事实 / 假设 / 未知项：
