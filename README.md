# 海宝星际围棋：千问 API 后端代理

前端仍由 GitHub Pages 提供静态托管，千问 API Key 只放在独立后端服务的环境变量中，不放进 HTML、浏览器或 Git 仓库。

## 一键部署代理到 Render

1. 将本仓库推送到 GitHub（后端入口在 `backend/`，根目录有 `render.yaml`）。
2. 登录 [Render](https://render.com/)，选择 **New → Blueprint**，连接 `woody0748-prog/ai_github`，按提示创建服务 `haibao-go-qwen-proxy`。
3. 在 Render 服务的 **Environment** 页面添加/填写：
   - `DASHSCOPE_API_KEY`：粘贴你在阿里云百炼创建的千问 API Key。只填在这里，不要发给 Copilot、不要贴在网页输入框、不要提交到 Git。
   - `QWEN_MODEL`：默认 `qwen-plus`，可按百炼账户可用模型调整。
   - `ALLOWED_ORIGIN`：保留 `https://woody0748-prog.github.io`，限制只允许你的 GitHub Pages 网站跨域调用。
4. 在 Render 部署日志中找到服务域名，例如 `https://haibao-go-qwen-proxy.onrender.com`。先打开该域名加 `/health`，看到 `{"ok":true,...}` 表示服务已启动。
5. 打开游戏，在“后端代理地址”中填 `https://你的Render域名/api/move`，点击“保存代理地址”，开启新对局即可。

Render 免费服务可能休眠，首次唤醒会慢一些；请查看 Render 当前套餐与额度。也可在其他支持 Node.js 的托管平台部署 `backend/`，设置相同环境变量。

## 本地运行

```bash
cd backend
npm install
# macOS/Linux
export DASHSCOPE_API_KEY='在此终端安全地粘贴你的 Key'
export ALLOWED_ORIGIN='http://localhost:8080'
npm start
```

Windows PowerShell：

```powershell
cd backend
npm install
$env:DASHSCOPE_API_KEY='在此终端安全地粘贴你的 Key'
$env:ALLOWED_ORIGIN='http://localhost:8080'
npm start
```

网页通过 `POST /api/move` 发送棋盘状态；后端调用 DashScope OpenAI 兼容 Chat Completions 接口。API Key 从 `DASHSCOPE_API_KEY` 环境变量读取。端点可通过 `QWEN_ENDPOINT` 覆盖。详细接口请参阅[阿里云百炼官方文档](https://help.aliyun.com/zh/model-studio/compatibility-of-openai-with-dashscope)。

## 安全与棋力说明

- **不要把真实 API Key 写入前端、README、GitHub Actions 日志或公开聊天。**如果曾经公开过，请立即在百炼控制台禁用并重新创建。
- 代理包含基础请求频率限制，但公开 URL 仍可能被滥用；可设置严格的 `ALLOWED_ORIGIN`，并在 Render/云平台增加认证、配额和访问限制，监控千问费用。
- CORS 不是身份认证，不能防止非浏览器直接请求。公开部署需要自行添加用户认证/速率限制及消费上限。
- 大语言模型并非围棋专用引擎，可能给出非法或较弱的着法。前端会检查落点并重试/使用明确提示的本地应急应手；专业棋力应接 KataGo 等围棋引擎。
