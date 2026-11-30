---
name: project-analysis
description: 当用户要求理解现有仓库、分析源码、梳理模块关系、追踪调用链、识别技术栈或提取项目开发规范时使用。
---

# Project Analysis

## 目标
用最少必要读取建立可靠项目上下文，避免脱离现有实现做设计和修改。

## 渐进读取
1. 先读 README、AGENTS.md、CLAUDE.md 和贡献规范。
2. 查看构建文件、依赖、目录和启动入口。
3. 定位任务涉及的 Controller/API、Service、Domain、Repository/Mapper。
4. 按需读取 DDL、配置、SQL、缓存、消息和测试。
5. 追踪调用方与被调用方，只扩展到关键行为可确认。

## Bug 调查模式
1. 重述实际行为、预期行为、运行环境和复现步骤。
2. 搜索完整错误信息、堆栈、调用位置、配置和近期变更；日志先脱敏。
3. 将已确认事实、假设和缺失证据分开记录。
4. 梳理调用链并按证据排列根因假设；没有证据时不得宣称根因已确认。
5. 证据不足时先提出低风险、能区分假设的只读检查，不立即修改。
6. 根因确认且获得授权后，交给 code-implementation 做最小修复，再用 test-design 增加回归测试。
7. 运行测试并检查相邻失败路径；记录准确命令和结果。

## 输出
技术栈与模块摘要、关键入口/调用链、相关文件/符号、已确认项目规范、事实标签、风险和唯一 next_action。

Bug 调查建议输出：evidence、root_cause_confidence（high/medium/low）、changed_files、verification_evidence、risks、follow_ups。

不遍历无关目录，不复制完整仓库内容，不根据目录名称臆造实现细节，不把代码阅读说成测试执行。
