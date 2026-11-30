# 海宝星际围棋：Windows 本地千问测试版

此版本使用纯 Python 标准库，不需要安装 Node.js、Flask 或 pip 包。后端只绑定 `127.0.0.1`，API Key 从当前 PowerShell 进程环境变量读取，网页代码和 GitHub 仓库都不会包含密钥。

## Windows 启动步骤

1. 确认 Python 可用：在 PowerShell 运行 `python --version`。如找不到命令，从 https://www.python.org/downloads/windows/ 安装 Python，并勾选 **Add python.exe to PATH**。
2. 解压项目 ZIP，打开能看到 `app.py`、`cosmic-go-ai.html` 的项目根目录，在地址栏输入 `powershell` 回车。
3. 输入 `Set-ExecutionPolicy -Scope Process Bypass`，再运行 `./run-windows.ps1`。脚本会隐藏提示输入 DashScope API Key。
4. 在浏览器打开 **http://127.0.0.1:8000/**。必须通过本地服务地址打开，不要双击 HTML，也不要打开 GitHub Pages。
5. 要聊棋可在右侧输入问题发送；点麦克风并允许权限，可口述聊天或说“简单点”“难一点”调整对弈难度。难度也可由下拉框或按钮调整，并影响之后 AI 落子。
6. 测试完成，在 PowerShell 按 **Ctrl+C** 停止服务。

默认 DashScope 地址为 `https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions`，默认模型 `qwen-plus`。要使用百炼控制台提供的专属地址/模型，在同一 PowerShell 窗口启动脚本前设置 `$env:QWEN_ENDPOINT='完整Chat Completions地址'`、`$env:QWEN_MODEL='模型名'`。Key 仍只在隐藏输入中填写。API Key 曾经出现在聊天中，应先撤销旧 Key 并创建新 Key。

## 功能与安全

- `/api/move` 为围棋 AI 生成落子；`/api/chat` 支持结合棋盘上下文的连续对话。两者都走本地 Python 代理。
- 语音识别由浏览器 Web Speech API 提供；需要 Edge/Chrome 支持和麦克风权限。若浏览器不支持，可用键盘输入或难度按钮。
- 本地代理只监听回环地址 `127.0.0.1`，不要通过隧道或端口映射暴露到公网。
- 通用大模型棋力有限；前端会检查基本合法性，但不能保证职业级判断。
