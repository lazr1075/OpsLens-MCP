# 0.6.0 验证范围

## 在本机复测

从干净的源码目录进入独立 Python 3.11+ 环境，先安装依赖。下列命令在仓库根目录执行。正式验收建议构建后将 wheel 安装到另一个空环境，核对 `doctor` 显示的安装位置和版本。

```bash
python -m pip install . build ruff
python -m pip check
python -I -m opslens_mcp doctor
python -m ruff check .
python -m ruff format --check .
python -m scripts.verify_examples
python -m unittest discover -s tests -v
python -m build
```

- Windows 本机测试集共 62 项，58 项通过，Linux 采集器集成 3 项及 Linux Docker CLI 检查 1 项跳过。保留 Linux 和 Windows 的 GitHub Actions 任务，未在本机执行云端 CI。
- [交换机测试](../tests/test_switches.py)对四种厂商配置和十项工具进行离线组合验证，并通过本机 AsyncSSH 模拟终端验证 SSH 连接、主机密钥拒绝、分页、命令顺序、复用、拒批、急停和摘要传递。模拟器和解析器使用合成数据，不代表特定型号或固件实测。
- 使用 MCP SDK 的 stdio 客户端分别启动 WorkBuddy、Codex 和 DeepSeek Harness 模式，核对工具清单及回放入口。未在三个宿主中逐一部署，没有接入生产服务器、交换机或大模型，不给出真实故障定位耗时承诺。
- 可选浏览器测试需另装 Playwright，并设置环境变量 `CHROME_BIN` 指向本机 Chrome 或安装 Playwright Chromium。在安装新版的环境中执行 `python scripts/replay_smoke.py`。脚本验证本机回环网页、权限恢复、重连、审批、端口点选和不同宽度下的布局，不操作 WorkBuddy 客户端。

## 真机验收建议

1. 记录设备型号、固件、命令回显语言和只读权限范围，核对主机指纹。开启逐批确认，从概览开始，核验不支持的命令是否明确返回证据缺口。
2. 手动选定已知端口，核对接口名称、速率、双工、收发方向、设备原始光功率和阈值。日志需核对时区。
3. 在不影响业务的情况下重复读取计数，确认递增值和时间间隔。不要为了验证故意断链、清空计数或修改设备。缺失指标不得推定为零。
4. 验证拒绝后没有发出该批查询，急停后新请求被拦截。退出连接器后才切换第二台设备。分享前检查摘要、别名和截图，避免泄漏运维信息。

[交换机配置](switch.md) · [上一版记录](validation-05.md)
