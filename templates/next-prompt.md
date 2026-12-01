# 下一棒接力卡：{{TASK_ID}}

目标客户端：{{NEXT_CLIENT}}
模型 Profile：{{NEXT_MODEL_PROFILE}}；实际模型 ID：{{RUNTIME_MODEL_ID_OR_UNKNOWN}}
思考档位：{{NEXT_THINKING}}；模式/风险：{{MODE}} / {{RISK_LEVEL}}
唯一目标：{{NEXT_GOAL}}

按顺序读取：
1. handoffs/ACTIVE_TASK.json（确认任务指针）
2. handoffs/{{TASK_ID}}/state.json（状态、授权、完整仓库 SHA）
3. handoffs/{{TASK_ID}}/evidence-bundle.md 与 diffs/<repo>.patch
4. state 指向的 Specs、冻结裁定和项目 Adapter

接手前必须：
- 核对 task_id、仓库 URL、分支、完整 SHA、当前 HEAD 和工作区状态
- 比较基线后的变化；除 handoffs/** 元数据外有任何变化，先暂停并重新评估
- 核验当前客户端实际模型 ID、思考档位和工具权限
- 确认 writer_lease 和文件范围；Reviewer 只读，不得修改被审产物

执行要求：
- 只完成 state.next_hop.goal，不扩大文件范围或擅自改变冻结裁定
- 缺少源码、Diff、测试或运行证据时标记 blocked / not_run，不得推测通过
- 不执行未授权的数据库、生产、资金、交易、部署或 CI/CD 操作

完成后写入对应 artifacts/ 或 reviews/，更新 state.json、evidence-bundle.md、next-prompt.md；记录真实 SHA、命令、退出码、未验证项，并释放 writer_lease。