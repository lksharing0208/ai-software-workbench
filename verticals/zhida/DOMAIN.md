# AI 职达领域规则

## 项目域映射
| 项目/关键词 | Adapter ID | 边界 |
|---|---|---|
| kunlun-tenant、租户端、租户账号、租户订单 | kunlun-tenant | 租户端 |
| kunlun、客户端、手机端/桌面端 | kunlun-client | 当前可见 Maven 聚合工程包含求职者 Java 服务/API/Gateway；不能据此声称已获取移动/桌面 UI 源码 |
| pangu-crm-mgt、管理端、运营后台 | pangu-crm-mgt | 管理后台；新增 Controller 类名使用 Kl 前缀 |
| zhuanxu、资产系统、资产额度、冻结、资产流水 | zhuanxu-assets | 资产系统底层服务 |

路径和源码事实必须从目标分支核验；Adapter 仅作导航线索。镜像/快照内容标记 MIRROR_ONLY。

## 领域硬约束
- 用户身份、租户身份和对象归属必须来自可信服务端上下文；不得信任请求参数中的 userId、userUuid、tenantId。
- C 端 ApiResult 与管理端 Result<T> 不可混用。
- pangu-crm-mgt 新增 Controller 使用 Kl 前缀；不得把此命名规则套用到其他项目。
- 求职追踪状态机不得复用 JobApplyRecordEntity.status；状态码核对当前 API、DDL、枚举和前端协议。
- 资产/权益变更核验账户、额度、冻结、批次、流水、并发和幂等。
- MySQL、PostgreSQL、ClickHouse 等 SQL 方言按目标模块真实配置核验。
- 各项目 Java/Spring 版本不同，依赖变更必须读取目标模块 POM。
- 跨项目任务明确调用方、提供方、数据所有者、身份/租户传播和事务边界。
