#!/usr/bin/env python3
"""Local-only Qwen proxy and static server for Haibao Cosmic Go.

Uses Python standard library only. Bind to loopback; do not expose this proxy publicly.
"""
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
ENDPOINT = os.environ.get(
    "QWEN_ENDPOINT",
    "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
)
MODEL = os.environ.get("QWEN_MODEL", "qwen-plus")


def json_response(handler, status, payload):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(body)


class Handler(BaseHTTPRequestHandler):
    server_version = "HaibaoLocal/1.0"

    def log_message(self, fmt, *args):
        # Do not log request bodies, headers, or secrets.
        super().log_message(fmt, *args)

    def do_GET(self):
        if self.path in ("/health", "/api/health"):
            return json_response(self, 200, {"ok": True, "service": "haibao-local-qwen"})
        path = "/cosmic-go-ai.html" if self.path in ("/", "/index.html") else self.path.split("?", 1)[0]
        if path not in ("/cosmic-go-ai.html", "/index.html"):
            return json_response(self, 404, {"error": "Not found"})
        file_path = ROOT / "cosmic-go-ai.html"
        try:
            content = file_path.read_bytes()
        except OSError:
            return json_response(self, 500, {"error": "Game HTML file is missing"})
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self):
        if self.path != "/api/move":
            return json_response(self, 404, {"error": "Not found"})
        api_key = os.environ.get("DASHSCOPE_API_KEY", "").strip()
        if not api_key:
            return json_response(self, 503, {"error": "请先在启动窗口配置 DASHSCOPE_API_KEY。"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 2 or length > 32_000:
                return json_response(self, 413, {"error": "请求体大小无效。"})
            data = json.loads(self.rfile.read(length))
            size, board = data.get("size"), data.get("board")
            color = data.get("color", 2)
            if size not in (9, 13, 19) or color not in (1, 2) or not isinstance(board, list) or len(board) != size:
                return json_response(self, 400, {"error": "棋盘参数无效。"})
            if any(not isinstance(row, list) or len(row) != size or any(type(cell) is not int or cell not in (0, 1, 2) for cell in row) for row in board):
                return json_response(self, 400, {"error": "棋盘数据格式无效。"})
            forbidden = data.get("forbidden", [])
            if not isinstance(forbidden, list) or len(forbidden) > 20:
                return json_response(self, 400, {"error": "禁着列表无效。"})
        except (ValueError, TypeError, json.JSONDecodeError):
            return json_response(self, 400, {"error": "无法解析请求参数。"})

        board_text = "\n".join(
            f"{y:02d}: " + " ".join("." if v == 0 else "X" if v == 1 else "O" for v in row)
            for y, row in enumerate(board)
        )
        color_name = "黑棋(X)" if color == 1 else "白棋(O)"
        prompt = (
            f"棋盘大小：{size}路。当前轮次：{data.get('turnNumber', 0)}。当前执棋：{color_name}。\n"
            "坐标从左上角开始、从0计数；x是列，y是行。X为黑棋，O为白棋，点号为空点。\n"
            f"当前棋盘：\n{board_text}\n"
            f"不得选这些前端规则校验失败的着点：{json.dumps(forbidden, ensure_ascii=False)}\n"
            '请只输出JSON：{"x":整数,"y":整数}；确实无合适着法才输出{"pass":true}。'
        )
        payload = {
            "model": MODEL,
            "messages": [
                {"role": "system", "content": "你是围棋对局助手。按标准围棋规则思考，优先立即提子、救活被打吃的棋串、避免自杀和送吃；开局优先角边布局。只返回一个JSON对象，不要Markdown或额外文字。"},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.15,
            "max_tokens": 120,
        }
        request = urllib.request.Request(
            ENDPOINT,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=35) as response:
                result = json.loads(response.read().decode("utf-8"))
            text = result.get("choices", [{}])[0].get("message", {}).get("content", "")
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
        except urllib.error.HTTPError as error:
            # Keep provider details out of browser responses; do not print key or full request.
            print(f"DashScope HTTP error: {error.code}")
            return json_response(self, 502, {"error": "千问调用失败，请检查新Key、模型和账户额度。"})
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            print(f"DashScope connection/response error: {type(error).__name__}")
            return json_response(self, 502, {"error": "无法连接千问或响应格式无效，请检查网络和端点。"})
        except Exception as error:
            print(f"Proxy error: {type(error).__name__}")
            return json_response(self, 502, {"error": "代理调用失败，请检查终端错误信息。"})


if __name__ == "__main__":
    print(f"海宝星际围棋本地服务：http://{HOST}:{PORT}/")
    print("API Key 只保存在当前 PowerShell 进程环境变量中；服务仅监听本机。按 Ctrl+C 停止。")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
