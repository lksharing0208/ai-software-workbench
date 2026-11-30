# ChatGPT 插件打包

先安装通用核心插件，再按项目安装一个垂直领域插件。Finance、Zhida、Legal、Writing 和 Short Drama 不应全部无差别加载。

运行 scripts/package_clients.py 后：
- dist/ai-software-workbench-chatgpt.zip：18 个通用 Skills。
- dist/chatgpt/verticals/finance.zip：Finance DOMAIN、Adapter、References、Templates、Roles 和 12 个金融 Skills。
- 其他领域插件按同样方式单独生成；没有领域 Skills 的 Adapter-only 包不生成插件 ZIP。

安装领域插件不代表获得目标业务仓库、GitHub、MCP、数据库或服务调用权限；这些能力由连接器和项目授权单独提供。
