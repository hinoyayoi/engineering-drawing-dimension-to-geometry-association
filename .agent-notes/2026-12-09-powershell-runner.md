# PowerShell 样图入口

- 新增 `scripts/run_cases.ps1`，自动准备并复用项目 Python 环境，将样图、输出和基线参数交给现有 Python 入口。运行成功后可打开报告。
- 验证了首次安装、Windows PowerShell 5.1 复跑时复用依赖，以及报告路径转交。两项 Python 回归测试通过，样图几何数据与基线一致。
