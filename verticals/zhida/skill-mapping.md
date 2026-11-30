# AI 职达插件与通用 Skills 映射

| AI 职达插件 Skill | 工作台通用入口 | 保留的领域内容 |
|---|---|---|
| ai-zhida-dev-workflow | ai-rd-workflow | 项目识别、状态、阶段和交付编排 |
| req-clarify | requirement-analysis | 项目/模块、调用方、数据所有者 |
| design-outline | architecture-design | 身份/租户传播、事务和集成边界 |
| design-detail | design-detail + api-design + database-design | DTO、DDL、状态机、幂等和兼容 |
| design-review | design-review | 租户隔离、数据一致性和生产风险 |
| code-implement | code-implementation | 项目结构和安全边界 |
| code-review | code-review | 真实 Diff、调用链和 P0–P3 |
| human-gate | human-gate | 资产/权限/跨服务高风险门禁 |

通用阶段由根级 Skills 维护；具体业务规则在 DOMAIN.md 和目标业务仓库 Adapter 中维护，避免两个地方复制流程。
