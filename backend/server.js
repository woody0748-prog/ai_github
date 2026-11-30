import express from 'express';

const app = express();
const PORT = Number(process.env.PORT || 3000);
const API_KEY = process.env.DASHSCOPE_API_KEY;
const QWEN_ENDPOINT = process.env.QWEN_ENDPOINT || 'https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions';
const QWEN_MODEL = process.env.QWEN_MODEL || 'qwen-plus';
const ALLOWED_ORIGIN = process.env.ALLOWED_ORIGIN || '*';
app.disable('x-powered-by');
app.use(express.json({ limit: '48kb' }));
app.use((req, res, next) => {
  res.setHeader('Access-Control-Allow-Origin', ALLOWED_ORIGIN);
  res.setHeader('Vary', 'Origin');
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type');
  if (req.method === 'OPTIONS') return res.sendStatus(204);
  next();
});
// Simple per-instance throttling; use provider/platform controls for stronger public abuse protection.
const buckets = new Map();
app.use('/api/', (req, res, next) => {
  const now = Date.now(), key = req.ip;
  const bucket = buckets.get(key) || { start: now, count: 0 };
  if (now - bucket.start > 60_000) { bucket.start = now; bucket.count = 0; }
  if (++bucket.count > 30) return res.status(429).json({ error: '请求过于频繁，请稍后再试。' });
  buckets.set(key, bucket);
  if (buckets.size > 5000) for (const [k, v] of buckets) if (now - v.start > 120_000) buckets.delete(k);
  next();
});
app.get('/health', (_req, res) => res.json({ ok: true, service: 'haibao-qwen-proxy' }));

async function callQwen(messages, maxTokens = 500) {
  if (!API_KEY) throw Object.assign(new Error('服务端尚未配置 DASHSCOPE_API_KEY。'), { status: 503 });
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 30_000);
  try {
    const upstream = await fetch(QWEN_ENDPOINT, {
      method: 'POST',
      headers: { Authorization: `Bearer ${API_KEY}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({ model: QWEN_MODEL, messages, temperature: 0.25, max_tokens: maxTokens }),
      signal: controller.signal
    });
    const payload = await upstream.json().catch(() => ({}));
    if (!upstream.ok) {
      console.error('DashScope request failed:', upstream.status, payload?.code || payload?.message || 'upstream error');
      throw Object.assign(new Error('千问调用失败，请检查 API Key、地域、模型和账户额度。'), { status: 502 });
    }
    const content = payload?.choices?.[0]?.message?.content;
    if (typeof content !== 'string' || !content.trim()) throw Object.assign(new Error('千问返回内容为空。'), { status: 502 });
    return content;
  } catch (error) {
    if (error.name === 'AbortError') throw Object.assign(new Error('千问请求超时，请重试。'), { status: 504 });
    throw error;
  } finally { clearTimeout(timeout); }
}
function validBoard(board, size) {
  return [9, 13, 19].includes(size) && Array.isArray(board) && board.length === size && board.every(row => Array.isArray(row) && row.length === size && row.every(cell => [0, 1, 2].includes(cell)));
}
function boardText(board) {
  return board.map((row, y) => `${String(y).padStart(2, '0')}: ${row.map(v => v === 0 ? '.' : v === 1 ? 'X' : 'O').join(' ')}`).join('\n');
}
app.post('/api/move', async (req, res) => {
  const { board, size, color, turnNumber = 0, forbidden = [] } = req.body || {};
  if (!validBoard(board, size) || ![1, 2].includes(color)) return res.status(400).json({ error: '棋盘或棋子参数无效。' });
  if (!Array.isArray(forbidden) || forbidden.length > 10) return res.status(400).json({ error: '禁着列表无效。' });
  const colorName = color === 1 ? '黑棋(X)' : '白棋(O)';
  const forbiddenText = forbidden.length ? `不得选择这些已知非法坐标：${JSON.stringify(forbidden)}。` : '';
  const system = '你是围棋对局助手。严格按标准围棋规则理解棋盘，为当前指定颜色选择一个合法且有棋理的着点。优先：立即提子、救活己方被打吃棋串、避免自杀/送吃、开局占角再走边。只返回一个JSON对象，不要markdown和解释，格式为 {"x":整数,"y":整数,"commentary":"一句简短中文棋意"}；实在无合适着法才返回 {"pass":true}。坐标从左上角开始、从0计数。';
  const prompt = `棋盘：${size}路；当前轮次：${turnNumber}；执棋：${colorName}。X=黑，O=白，.=空。坐标x为列、y为行。\n${boardText(board)}\n${forbiddenText}\n请选择当前颜色的落点，只输出JSON。`;
  try {
    const text = await callQwen([{ role: 'system', content: system }, { role: 'user', content: prompt }], 180);
    const match = text.match(/\{[\s\S]*?\}/);
    if (!match) return res.status(502).json({ error: '千问没有返回 JSON 落点。' });
    let move;
    try { move = JSON.parse(match[0]); } catch { return res.status(502).json({ error: '千问返回的 JSON 无法解析。' }); }
    if (move.pass === true) return res.json({ pass: true });
    if (!Number.isInteger(move.x) || !Number.isInteger(move.y) || move.x < 0 || move.y < 0 || move.x >= size || move.y >= size) return res.status(502).json({ error: '千问返回的坐标超出棋盘。' });
    return res.json({ move: { x: move.x, y: move.y }, commentary: typeof move.commentary === 'string' ? move.commentary.slice(0, 240) : '' });
  } catch (error) { return res.status(error.status || 502).json({ error: error.message || '代理调用失败。' }); }
});

app.post('/api/chat', async (req, res) => {
  const { question, context, history = [] } = req.body || {};
  if (typeof question !== 'string' || !question.trim() || question.length > 700) return res.status(400).json({ error: '问题不能为空且不能超过700字。' });
  if (!context || !validBoard(context.board, context.size)) return res.status(400).json({ error: '棋盘上下文无效。' });
  if (!Array.isArray(history) || history.length > 12) return res.status(400).json({ error: '对话历史格式无效。' });
  const safeHistory = history.filter(m => m && ['user', 'assistant'].includes(m.role) && typeof m.content === 'string').slice(-8).map(m => ({ role: m.role, content: m.content.slice(0, 700) }));
  const contextText = `当前棋盘${context.size}路。X=黑棋，O=白棋，.=空点。当前轮到${String(context.turn).slice(0, 12)}。黑棋提子${Number(context.captures?.black) || 0}，白棋提子${Number(context.captures?.white) || 0}。棋盘坐标从左上角开始，x/y从0计。\n${boardText(context.board)}\n最近棋谱：${typeof context.moves === 'string' ? context.moves.slice(0, 1200) : '暂无'}`;
  const system = '你是亲切、严谨的中文围棋陪练和老师。结合用户提供的当前棋盘和棋谱回答，讲清楚围棋规则、气、打吃、连接、死活、布局和候选方向。不要假装确定看不清的死活；区分确定规则与棋理建议。若用户请求着法，给出坐标及简短理由，但提醒网页会校验合法性。回答简洁易懂，适合初学者，不要输出隐藏思维链。';
  try {
    const content = await callQwen([{ role: 'system', content: system }, { role: 'user', content: `【当前局面】\n${contextText}` }, ...safeHistory, { role: 'user', content: question.trim() }], 650);
    return res.json({ reply: content.slice(0, 5000) });
  } catch (error) { return res.status(error.status || 502).json({ error: error.message || '代理调用失败。' }); }
});
app.listen(PORT, () => console.log(`Haibao Go Qwen proxy listening on ${PORT}`));
