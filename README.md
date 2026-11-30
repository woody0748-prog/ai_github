# 海宝星际围棋：Windows 本地千问测试版

此版本使用纯 Python 标准库，不需要安装 Node.js、Flask 或 pip 包。后端只绑定 `127.0.0.1`，API Key 从当前 PowerShell 进程环境变量读取，网页代码和 GitHub 仓库都不会包含密钥。

## Windows 启动步骤

1. 确认 Python 可用：在 PowerShell 运行 `python --version`。如果找不到命令，请从 https://www.python.org/downloads/windows/ 安装 Python，并勾选 **Add python.exe to PATH**。
2. 解压项目 ZIP，打开解压后的项目根目录（能看到 `app.py`、`cosmic-go-ai.html`）。在该文件夹空白处右键，选择“在终端中打开”。
3. 运行：

   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass
   .\run-windows.ps1
   ```

   脚本会以不回显的方式提示输入 DashScope Key；粘贴后按 Enter。请使用新建的 Key，不要复用曾发在聊天中的旧 Key。Key 仅用于当前进程，退出时会清除。
4. 看到本地服务地址后，在浏览器打开 **http://127.0.0.1:8000/**。必须使用这个地址，不要双击 HTML 文件，也不要打开 GitHub Pages 地址。页面和代理由同一个本地 Python 服务提供，前端默认调用 `/api/move`。
5. 测试完成，在 PowerShell 按 **Ctrl+C** 停止服务。

若脚本策略或文件关联阻止运行，可以在项目根目录 PowerShell 直接用以下方式启动（Key 输入不回显）：

```powershell
$secure = Read-Host '输入新的 DashScope API Key' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
  $env:DASHSCOPE_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
  $env:QWEN_MODEL = 'qwen-plus'
  python .\app.py
} finally {
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
  Remove-Item Env:\DASHSCOPE_API_KEY -ErrorAction SilentlyContinue
}
```

健康检查：打开 http://127.0.0.1:8000/health，应看到 `{"ok":true,...}`。

## 说明

- 代理地址固定为本机同源 `/api/move`，不需要在游戏页面填写代理 URL。
- 千问通用大模型并非围棋专用引擎。网页会校验占点、自杀和简单劫争；模型给出非法着法时会要求重新选择，棋力不保证职业水平。
- 这是本地测试服务器，不要通过端口映射、隧道或公网反向代理暴露到互联网。
- API Key 曾经出现在聊天中，应先在阿里云百炼撤销旧 Key，并创建新 Key 再使用。
