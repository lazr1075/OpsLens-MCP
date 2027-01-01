# 测试与发布

在仓库根目录使用 Python 3.11+ 的独立虚拟环境。

```sh
python -m pip install -e . ruff build
python -m pip check
python -m ruff check .
python -m ruff format --check .
python -m unittest discover -s tests -v
python -m build
```

测试不读取真实节点配置。回环测试在 `127.0.0.1` 随机端口启动临时 SSH 服务，使用临时密钥，验证公钥认证、拒绝未知主机、连接复用、自动生成的客户端配置与 MCP 调用。回环服务返回模拟数据，绝不执行客户端上传的内容。Linux 测试单独启动本地采集器，验证系统检查、输出上限及文件边界。非 Linux 环境显式跳过这些用例。另一个 Linux 用例要求安装 Docker CLI，所有指令明确指向临时 Unix socket 上的模拟 API，不依赖正在运行的 Docker daemon。无 Docker CLI 时该用例跳过。

提交新检查时请同时提供命令参数、输出上限、失败语义、数据暴露范围、合成样例与测试。远程采集器需保持 Python 3.8 语法及纯标准库。更改工具时同步更新 [工具清单](docs/tools.md) 和技能说明。

## 发布前检查

1. 确认 Windows 和 Linux CI 完成，分别检查完整测试和平台跳过项。使用新的虚拟环境安装 wheel，在仓库外运行 `opslens demo` 和 `opslens client-config --demo`。
2. 用可丢弃的授权测试环境核对实际 systemd、Docker、Swarm 版本差异，检查实例标签和服务器时间。未测试的环境如实列为限制。不要把回环延时当成生产性能承诺。
3. 检查跟踪文件清单，排除任何本机配置、密钥、数据库、构建目录及审计日志。公开源码包应包含技能、示例、测试和文档。wheel 仅安装命令及运行时代码。
4. 维护者确认许可证、版本和变更记录后再打标签发布。仅在需要分发到包索引时另行核实项目名可用性。
