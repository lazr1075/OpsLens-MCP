# WorkBuddy、Codex 和 DeepSeek Harness

同一个 Python 包通过 stdio 按配置提供 11 个 Linux 或 10 个[交换机](switch.md)只读诊断工具。打开回放后会多一个本地工具。它不发起 SSH，也不计入诊断次数。客户端与 MCP 须在同一台电脑、同一网络环境下运行，回环地址不跨容器或远程工作区。

| 客户端 | 生成选项 | 输出 | 回放工具 | 默认端口 |
|---|---|---|---|---|
| WorkBuddy | `--workbuddy` 或 `--client workbuddy` | [JSON](../examples/workbuddy.demo.json) | `workbuddy_replay` → 内置 `present_files` | 37463 |
| Codex | `--client codex` | [TOML](../examples/codex.demo.toml) | `diagnostic_replay` | 37464 |
| DeepSeek Harness | `--client deepseek` | [Cordis 补丁](../examples/deepseek.cordis.patch.yml) | `diagnostic_replay` | 37465 |

## 从旧名称迁移

如果已经部署过旧版，请停用原连接器并保留旧配置备份。在新目录按[安装说明](../README.md#安装与接入)安装 OpsLens MCP，运行 `opslens doctor` 确认 `installation` 为 `verified`。两种包名可以同时存在，安装新版不会自动切换客户端。请确认版本为 0.6.0，并核对实际加载的目录以 `opslens_mcp` 结尾。

| 用途 | 旧名称 | 新名称 |
|---|---|---|
| 安装包和 MCP 连接器 | `linux-mcp-diagnostics` | `opslens-mcp` |
| 命令行 | `linux-diag` | `opslens` |
| Python 入口 | `python -m linux_diag` | `python -m opslens_mcp` |
| 配套技能 | `linux-mcp-diagnostics` | `opslens-diagnostics` |

用下方命令重新生成对应条目，替换旧条目，保留自己的 `--config`、`--panel`、`--audit`、审批方式和自定义端口。使用技能时改为导入 [opslens-diagnostics](../skills/opslens-diagnostics/SKILL.md)。重连后先核实主机别名和模式，再开始检查。

单实例锁、急停状态和回放配对格式保持兼容。首次升级请关闭旧页，用新连接器重新获取只读链接。旧版完全退出后才可复用同一入口和审计文件。请勿向助手发送私有控制台 HTML 或配对密钥。

## 生成配置

先按 [安装说明](setup.md) 安装。本示例用 Windows PowerShell，当前目录为仓库或解压目录，父目录应为已存在的个人私有目录。Linux 下改用虚拟环境的 `bin/python`。下面的命令仅打印设置，不写入任何客户端。

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -I -m opslens_mcp doctor
& $py -I -X utf8 -m opslens_mcp client-config --demo --workbuddy --panel ../wb.html --audit ../wb.jsonl
& $py -I -X utf8 -m opslens_mcp client-config --demo --client codex --panel ../codex.html --audit ../codex.jsonl
& $py -I -X utf8 -m opslens_mcp client-config --demo --client deepseek --panel ../deepseek.html --audit ../deepseek.jsonl
```

每个客户端只合并自己的服务条目，使用不同的 HTML 和 JSONL 路径。保留已有配置，避免重复同名条目。生成命令使用绝对解释器路径和 `-I`，让 Python 从安装环境加载包。修改源码后要重新安装。

## WorkBuddy

按[右栏步骤](workbuddy.md)导入 JSON 和技能。新会话首次查看时，模型要把 `workbuddy_replay` 给出的完整 `files` 交给内置 `present_files`，确认返回值包含预览成功的地址。无须打开外部浏览器。

## Codex

将输出合并到用户的 `~/.codex/config.toml` 或相应 `CODEX_HOME` 下的 `config.toml`。重新加载客户端后可用 `codex mcp get opslens-mcp` 核对解释器与参数。可参阅 [Codex MCP 官方说明](https://developers.openai.com/codex/mcp/)。

## DeepSeek Harness

Desktop / Web 的活动配置须已有 MCP 管理器。将输出的 `- insert:` 条目合入该配置的 `cordis.patch.yml`，与现有补丁保持同一列表层级，保存为 UTF-8。重新加载该配置。若选择通过客户端的 MCP 设置添加 stdio 服务，照填示例中 `serverName`、`command`、`args`、`transport` 和超时即可，两种方式选一种。没有管理器的自定义 profile 需先按[官方 MCP 管理器说明](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-manager/README.md)挂载管理器。不要把补丁当作完整的主配置。

本版使用 Harness 已有的 `@deepseek-ai/dsh-mcp-manager/server` 注册入口。以后做原生插件时可复用相同的启动参数和工具协议。本包不需要安装第三方 Node 插件。

## Codex 和 Harness 的验收提示

> 仅调用 diagnostic_replay，显示版本、模式和近期检查。确认 mode 是 demo 后再调用一次 incident，然后再次读回放，确认出现这次记录。不要打开系统浏览器，不读取本地 HTML，不替我操作管控。

这两个宿主可直接在对话中看最近 10 条检查的名称、时间、状态与耗时，以及历史条数。需要图形界面时，本人将返回的只读链接粘贴到能访问本机的内置浏览器。是否有网页侧栏取决于宿主。没有内置预览也能阅读对话摘要。工具不会自行启动浏览器。首次链接、私有入口和配对文件均不要公开。

## 切换到真实节点

- 只在一个客户端启用真实配置，先完全退出其余真实 MCP 进程。暂停、断开 SSH 或关闭回放页不会释放实例锁。多个演示实例可用独立的端口和文件。
- 把生成命令中的 `--demo` 换成 `--config ../node.local.toml`。主机密钥、只读权限和日志映射见[配置说明](setup.md)。按需加 `--confirm`。请先确认自己能手动打开面板审批，再启用逐批确认。
- `--panel-port` 优先于 `OPSLENS_PANEL_PORT`，未设置时兼容旧变量 `LINUX_DIAG_PANEL_PORT`，随后使用表中的默认值。合法范围 0 至 65535。0 为随机端口，仅适用于临时试验。固定端口冲突会明确失败，不会静默换端口。端口可按客户端分别调整。
- Codex 与 Harness 省略 `--panel` 时只提供当前设备的诊断工具。通用 stdio 客户端可直接运行 `client-config --demo` 生成 JSON。仅启用 `--panel` 时采用私有控制台模式和随机端口。
