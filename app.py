#!/usr/bin/env python3
"""Local-only Qwen proxy and static server for Haibao Cosmic Go (stdlib only)."""
import json
import os
import re
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1"
PORT = int(os.environ.get("PORT", "8000"))
ENDPOINT = os.environ.get("QWEN_ENDPOINT", "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions")
MODEL = os.environ.get("QWEN_MODEL", "qwen-plus")
DIFFICULTIES = {
    "easy": "轻松陪练：优先选择容易理解、稳健且不刻意惩罚新手的着法；适当留出练习空间。",
    "normal": "标准陪练：选择合理、有棋理的着法，兼顾布局、攻守和棋形。",
    "hard": "进阶挑战：尽量选择有竞争力的着法，重视战术、厚薄、攻防和全局效率，但仍要遵守规则。",
}


def json_response(handler, status, payload):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(body)


def ask_qwen(messages, max_tokens=300, temperature=0.55):
    api_key = os.environ.get("DASHSCOPE_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("请先在启动窗口配置 DASHSCOPE_API_KEY。")
    payload = {"model": MODEL, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    request = urllib.request.Request(ENDPOINT, data=json.dumps(payload).encode("utf-8"), headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=35) as response:
        result = json.loads(response.read().decode("utf-8"))
    text = result.get("choices", [{}])[0].get("message", {}).get("content", "")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("千问返回内容为空。")
    return text.strip()


def board_valid(board, size):
    return (size in (9, 13, 19) and isinstance(board, list) and len(board) == size
            and all(isinstance(row, list) and len(row) == size
                    and all(type(cell) is int and cell in (0, 1, 2) for cell in row) for row in board))


def board_text(board):
    return "\n".join(f"{y:02d}: " + " ".join("." if v == 0 else "X" if v == 1 else "O" for v in row) for y, row in enumerate(board))


def call_error(error):
    if isinstance(error, urllib.error.HTTPError):
        print(f"DashScope HTTP error: {error.code}")
        return "千问调用失败，请检查新Key、模型和账户额度。"
    if isinstance(error, (urllib.error.URLError, TimeoutError)):
        print(f"DashScope connection error: {type(error).__name__}")
        return "无法连接千问，请检查网络和 API 地址。"
    if isinstance(error, json.JSONDecodeError):
        return "千问响应格式无效，请检查 API 地址和模型。"
    if isinstance(error, RuntimeError):
        return str(error)
    print(f"Proxy error: {type(error).__name__}")
    return "代理调用失败，请检查终端错误信息。"


class Handler(BaseHTTPRequestHandler):
    server_version = "HaibaoLocal/1.1"

    def do_GET(self):
        if self.path in ("/health", "/api/health"):
            return json_response(self, 200, {"ok": True, "service": "haibao-local-qwen"})
        if self.path.split("?", 1)[0] not in ("/", "/index.html", "/cosmic-go-ai.html"):
            return json_response(self, 404, {"error": "Not found"})
        try:
            content = (ROOT / "cosmic-go-ai.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(content)
        except OSError:
            json_response(self, 500, {"error": "Game HTML file is missing"})

    def read_body(self, limit=32000):
        length = int(self.headers.get("Content-Length", "0"))
        if length < 2 or length > limit:
            raise ValueError("请求体大小无效。")
        return json.loads(self.rfile.read(length))

    def do_POST(self):
        if self.path not in ("/api/move", "/api/chat"):
            return json_response(self, 404, {"error": "Not found"})
        try:
            data = self.read_body(48000)
            size, board = data.get("size"), data.get("board")
            if not board_valid(board, size):
                return json_response(self, 400, {"error": "棋盘数据格式无效。"})
            difficulty = data.get("difficulty", "normal")
            if difficulty not in DIFFICULTIES:
                difficulty = "normal"
            if self.path == "/api/move":
                return self.handle_move(data, board, size, difficulty)
            return self.handle_chat(data, board, size, difficulty)
        except (ValueError, TypeError, json.JSONDecodeError) as error:
            return json_response(self, 400, {"error": str(error) or "无法解析请求参数。"})

    def handle_move(self, data, board, size, difficulty):
        color = data.get("color", 2)
        if color not in (1, 2):
            return json_response(self, 400, {"error": "棋子颜色无效。"})
        forbidden = data.get("forbidden", [])
        if not isinstance(forbidden, list) or len(forbidden) > 20:
            return json_response(self, 400, {"error": "禁着列表无效。"})
        color_name = "黑棋(X)" if color == 1 else "白棋(O)"
        prompt = (f"棋盘：{size}路；轮次：{data.get('turnNumber', 0)}；执棋：{color_name}。x为列、y为行，坐标从0开始。\n"
                  f"X黑，O白，.空。\n{board_text(board)}\n不要选择这些已知非法点：{json.dumps(forbidden, ensure_ascii=False)}\n"
                  f"难度要求：{DIFFICULTIES[difficulty]}\n只输出JSON：{{\"x\":整数,\"y\":整数}}；无合适着法才输出{{\"pass\":true}}。")
        messages = [
            {"role": "system", "content": "你是友善、有鼓励感的围棋陪练。先遵守标准围棋规则，选择合法着点。情绪价值要真诚自然、简短，不要夸大棋力。回答必须只包含一个JSON对象。"},
            {"role": "user", "content": prompt},
        ]
        try:
            text = ask_qwen(messages, 140, 0.2)
            match = re.search(r"\{[\s\S]*?\}", text)
            if not match:
                return json_response(self, 502, {"error": "千问未返回可解析的JSON着法。"})
            move = json.loads(match.group(0))
            if move.get("pass") is True:
                return json_response(self, 200, {"pass": True})
            x, y = move.get("x"), move.get("y")
            if type(x) is not int or type(y) is not int or not (0 <= x < size and 0 <= y < size):
                return json_response(self, 502, {"error": "千问返回的坐标超出棋盘。"})
            return json_response(self, 200, {"move": {"x": x, "y": y}})
        except Exception as error:
            return json_response(self, 502, {"error": call_error(error)})

    def handle_chat(self, data, board, size, difficulty):
        question = data.get("question")
        if not isinstance(question, str) or not question.strip() or len(question) > 700:
            return json_response(self, 400, {"error": "请发送不超过700字的问题。"})
        context = (f"棋盘：{size}路；当前轮到{'黑棋' if data.get('turn', 1) == 1 else '白棋'}；"
                   f"黑棋提子 {int(data.get('blackCaptures', 0) or 0)}，白棋提子 {int(data.get('whiteCaptures', 0) or 0)}。\n"
                   f"X黑，O白，.空。\n{board_text(board)}")
        raw_history = data.get("history", [])
        if not isinstance(raw_history, list):
            raw_history = []
        history = []
        for item in raw_history[-8:]:
            if isinstance(item, dict) and item.get("role") in ("user", "assistant") and isinstance(item.get("content"), str):
                history.append({"role": item["role"], "content": item["content"][:700]})
        messages = [
            {"role": "system", "content": ("你是海宝，温暖、轻松、有幽默感的中文围棋陪练。陪用户聊天式下棋，给出真诚积极的情绪支持，也要具体讲清棋理；避免空洞吹捧。"
                "用户可能通过语音提出调整难度。若用户在聊天中要求更简单/更难，友好确认，并说明可使用界面的难度选择或语音难度按钮；不要声称已改变难度，除非界面已传入新难度。"
                f"当前AI下棋难度为：{difficulty}。当前棋盘只用于回答分析，不要输出落子JSON。若用户的问题不是围棋，也自然回应。")},
            {"role": "user", "content": f"【当前棋局】\n{context}"},
            *history,
            {"role": "user", "content": question.strip()},
        ]
        try:
            reply = ask_qwen(messages, 450, 0.7)
            return json_response(self, 200, {"reply": reply[:3000]})
        except Exception as error:
            return json_response(self, 502, {"error": call_error(error)})

    def log_message(self, fmt, *args):
        # Do not log request bodies, headers, or secrets.
        super().log_message(fmt, *args)


if __name__ == "__main__":
    print(f"海宝星际围棋本地服务：http://{HOST}:{PORT}/")
    print("API Key 只在本机进程环境变量中；服务仅监听本机。按 Ctrl+C 停止。")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
