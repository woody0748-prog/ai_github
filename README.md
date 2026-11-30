# 海宝星际围棋：千问 API 后端代理

前端由 GitHub Pages 托管。千问 API Key 仅保存在后端托管平台环境变量，绝不要写进 HTML、浏览器或 Git 仓库。

## 部署到 Render

1. 在 Render 选择 **New → Blueprint**，连接 `woody0748-prog/ai_github`，使用根目录 `render.yaml` 创建服务。后端入口位于 `backend/`。
2. 在 Render 服务的 **Environment** 中添加 `DASHSCOPE_API_KEY`，粘贴百炼控制台创建的 Key。可选设置 `QWEN_MODEL`（默认 `qwen-plus`）及 `QWEN_ENDPOINT`（默认 DashScope OpenAI 兼容接口）。
3. `ALLOWED_ORIGIN` 设为游戏网站的来源 `https://woody0748-prog.github.io`。Render 生成服务域名后，访问 `https://你的服务域名/health` 确认返回 `{"ok":true,...}`。
4. 在游戏 **安全连接 / PROXY** 卡片填服务根地址，如 `https://haibao-go-qwen-proxy.onrender.com`，点击“保存代理地址”。前端自动调用 `/api/move` 和 `/api/chat`。
5. API Key 粘贴位置只在 Render 服务的 **Environment → Add Environment Variable**：键名 `DASHSCOPE_API_KEY`，值为百炼 API Key。不要将密钥发给 Copilot 或贴入网页代理地址框。

Render Blueprint 也可请求在部署时输入 `DASHSCOPE_API_KEY`。如果 Render 没有提示，部署后去 Environment 页面新增即可，再触发 redeploy。

## 功能

- `/api/move`：为指定黑/白棋色生成候选落点，供玩家对 AI 和 AI 自对弈使用。
- `/api/chat`：传入问题、当前棋盘和有限对话历史，返回围棋教学/局势讲解。
- 前端保留规则校验；模型着法遇到非法时会校验重试或使用提示过的本地简易兜底。
- AI 自对弈连续调用模型会消耗 API 额度，请暂停或停止；后端有每 IP 每分钟 30 次的基础限流。

## 本地运行

```bash
cd backend
npm install
export DASHSCOPE_API_KEY='在本地终端粘贴 Key，不要提交'
export ALLOWED_ORIGIN='http://localhost:8080'
npm start
```

Windows PowerShell：

```powershell
cd backend
npm install
$env:DASHSCOPE_API_KEY='在本地终端粘贴 Key，不要提交'
$env:ALLOWED_ORIGIN='http://localhost:8080'
npm start
```

千问采用 DashScope OpenAI 兼容 Chat Completions 接口。参考：[阿里云百炼官方文档](https://help.aliyun.com/zh/model-studio/compatibility-of-openai-with-dashscope)。

## 安全提醒

- 如果 Key 曾公开，立即在百炼禁用并重新创建。
- 这是公开网页服务；CORS 不等于身份认证，基础内存限流也不适合抵御有意滥用。请在云服务设置消费预算/告警，必要时添加用户认证和更强的分布式限流。不要把它当作可无限公开使用的免费 API。
- 千问是通用大模型而非专业围棋引擎。网页会校验坐标合法性，但语言模型仍可能给出较弱的棋理建议。
