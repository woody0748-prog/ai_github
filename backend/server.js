import express from 'express';

const app = express();
const PORT = Number(process.env.PORT || 3000);
const API_KEY = process.env.DASHSCOPE_API_KEY;
const QWEN_ENDPOINT = process.env.QWEN_ENDPOINT || 'https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions';
const QWEN_MODEL = process.env.QWEN_MODEL || 'qwen-plus';
const ALLOWED_ORIGIN = process.env.ALLOWED_ORIGIN || '*';

app.disable('x-powered-by');
app.use(express.json({ limit: '32kb' }));
app.use((req, res, next) => {
  res.setHeader('Access-Control-Allow-Origin', ALLOWED_ORIGIN);
  res.setHeader('Vary', 'Origin');
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type');
  if (req.method === 'OPTIONS') return res.sendStatus(204);
  next();
});

// Basic per-process request throttling to reduce accidental/API-key abuse.
const buckets = new Map();
app.use('/api/', (req, res, next) => {
  const now = Date.now();
  const key = req.ip;
  const bucket = buckets.get(key) || { start: now, count: 0 };
  if (now - bucket.start > 60_000) { bucket.start = now; bucket.count = 0; }
  bucket.count++;
  buckets.set(key, bucket);
  if (bucket.count > 20) return res.status(429).json({ error: '请求过于频繁，请稍后再试。' });
  next();
});

app.get('/health', (_req, res) => res.json({ ok: true, service: 'haibao-qwen-proxy' }));

app.post('/api/move', async (req, res) => {
  if (!API_KEY) return res.status(503).json({ error: '服务端尚未配置 DASHSCOPE_API_KEY。' });
  const { board, size, color, turnNumber, forbidden = [] } = req.body || {};
  if (![9, 13, 19].includes(size) || color !== 2 || !Array.isArray(board) || board.length !== size || board.some(row => !Array.isArray(row) || row.length !== size || row.some(cell => ![0, 1, 2].includes(cell)))) {
    return res.status(400).json({ error: '棋盘参数无效。' });
  }
  if (!Array.isArray(forbidden) || forbidden.length > 10) return res.status(400).json({ error: '禁着列表无效。' });

  const boardText = board.map((row, y) => `${String(y).padStart(2, '0')}: ${row.map(v => v === 0 ? '.' : v === 1 ? 'X' : 'O').join(' ')}`).join('\n');
  const forbiddenText = forbidden.length ? `\n不得选择这些已被规则判为非法的坐标：${JSON.stringify(forbidden)}。` : '';
  const system = '你是围棋对局助手。你必须依据给出的棋盘和标准围棋规则选择一个白棋（O）落点。优先考虑提子、救活被打吃的棋串、避免自杀与明显送吃，开局优先角和边。只输出一个 JSON 对象，不要 Markdown 或解释，格式严格为 {"x":整数,"y":整数}；只有确实没有安全合法着法时才输出 {"pass":true}。坐标从左上角开始、从0计数。';
  const prompt = `棋盘大小：${size}路。当前轮次：${turnNumber}。X=黑棋，O=白棋，.=空点。请为白棋选点。\n${boardText}${forbiddenText}\n只返回JSON。`;

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 25_000);
  try {
    const upstream = await fetch(QWEN_ENDPOINT, {
      method: 'POST',
      headers: { 'Authorization': `Bearer ${API_KEY}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({ model: QWEN_MODEL, messages: [{ role: 'system', content: system }, { role: 'user', content: prompt }], temperature: 0.15, max_tokens: 120 }),
      signal: controller.signal
    });
    const payload = await upstream.json().catch(() => ({}));
    if (!upstream.ok) {
      console.error('DashScope request failed:', upstream.status, payload?.code || payload?.message || 'upstream error');
      return res.status(502).json({ error: '千问服务调用失败，请检查 API Key、地域和模型配置。' });
    }
    const text = payload?.choices?.[0]?.message?.content;
    if (typeof text !== 'string') return res.status(502).json({ error: '千问返回内容为空或格式不支持。' });
    const match = text.match(/\{[\s\S]*?\}/);
    if (!match) return res.status(502).json({ error: '千问没有返回 JSON 落点。' });
    let move;
    try { move = JSON.parse(match[0]); } catch { return res.status(502).json({ error: '千问返回的 JSON 无法解析。' }); }
    if (move.pass === true) return res.json({ pass: true });
    if (!Number.isInteger(move.x) || !Number.isInteger(move.y) || move.x < 0 || move.y < 0 || move.x >= size || move.y >= size) {
      return res.status(502).json({ error: '千问返回的坐标超出棋盘。' });
    }
    // The browser independently enforces captures, suicide, occupancy and ko rules.
    return res.json({ move: { x: move.x, y: move.y } });
  } catch (error) {
    if (error.name === 'AbortError') return res.status(504).json({ error: '千问请求超时，请重试。' });
    console.error('Proxy error:', error.message);
    return res.status(502).json({ error: '代理无法连接千问服务，请检查网络和端点配置。' });
  } finally {
    clearTimeout(timeout);
  }
});

app.listen(PORT, () => console.log(`海宝围棋 Qwen proxy listening on ${PORT}`));
