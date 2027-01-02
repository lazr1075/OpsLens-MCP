# 0.5.0 验证记录

以下是改名前 0.5.0 的验证记录。改名后的客户端接入步骤见[迁移说明](clients.md#从旧名称迁移)。

所有诊断调用均使用演示数据或回环测试端点。未连接生产主机，没有修改任何日常客户端配置。

| 验证范围 | 结果与边界 |
|---|---|
| Windows / Python 3.12 | 51 项中通过 47 项。当前平台跳过三个 Linux 采集器用例和一个 Linux Docker CLI 用例。包含回环 SSH、stdio、单实例锁、配置生成、审批与只读访问隔离 |
| WorkBuddy 接口 | 从安装包启动真实 stdio 进程，核对 `workbuddy_replay` 结果、查看和管控权限。使用独立无头 Chrome 运行窄屏回放页面。未替换用户 WorkBuddy 连接器，也未在用户实际侧栏里执行新版 |
| 重启与掉线 | 同端口停止并重新拉起进程，已打开的页面恢复新会话、保留历史入口、清除旧管控权限。验证刷新、临时 403、禁止存储时在本进程内刷新、端口冲突、过期凭据、撤销与更换目标 |
| Codex | 独立 CODEX_HOME，CLI 0.180.0-alpha.5.1 读取 TOML。通过 app-server 列出 12 个工具，调用 `incident` 和 `diagnostic_replay`，未调用模型 |
| DeepSeek Harness | 0.4.0-rc.1 安装包自带的 YAML 解析器、MCP 管理器注册行校验与 MCP 客户端 SDK 2.2.0。发现 12 个工具，调用 `incident` 与 `diagnostic_replay`。未修改活动 profile 或进行桌面模型对话 |

## 复测

安装 wheel 或执行 `python -m pip install .`。在同一虚拟环境运行以下命令。浏览器测试的 Playwright 和 Chromium 仅用于开发验证。已安装 Chromium 系浏览器时，可将环境变量 `CHROME_BIN` 指向该程序，不必下载测试浏览器。

```sh
python -I -m opslens_mcp doctor
python -m unittest discover -s tests -v
python -m pip install playwright
python -m playwright install chromium
python -I scripts/replay_smoke.py
```

在实际客户端验收时，按[三平台接入](clients.md)选择演示模式。WorkBuddy 还需核对 `present_files` 已成功预览，刷新并重连后确认页脚版本、只读身份和历史记录。回放页显示连接成功只能证明本地面板在线。
