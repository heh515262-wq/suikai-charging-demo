"""穗开充电 · 广州公共充电与清分平台 Demo。运行 python -X utf8 server.py。"""

import argparse
import json
import mimetypes
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit
from urllib.request import urlopen

from backend import ai_engine
from backend.state import ApiError, State, require_role, required
from backend.views import dashboard, public_stations


LOCK = threading.RLock()
PUBLIC = Path(__file__).resolve().parent / "public"
MIME = {".html": "text/html", ".css": "text/css", ".js": "application/javascript",
        ".svg": "image/svg+xml", ".json": "application/json"}
IMAGES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
          ".webp": "image/webp", ".ico": "image/x-icon"}
ERRORS = {400: "BAD_REQUEST", 401: "UNAUTHORIZED", 403: "FORBIDDEN",
          404: "NOT_FOUND", 409: "CONFLICT"}


def route(state, method, path, query, authorization, body):
    if not re.fullmatch(r"/api/orders/[^/]+/stop", path):
        state.advance_all()
    scheme, _, token = authorization.partition(" ")
    session = state.sessions.get(token)
    reviews = re.fullmatch(r"/api/stations/([^/]+)/reviews", path)
    if (path in ("/api/scan", "/api/stations", "/api/customer/assistant") or reviews) and session:
        require_role(session["user"], "customer")
    if method == "POST" and path == "/api/customer/assistant":
        question = required(body, "query")
        if len(question) > 120:
            raise ApiError(400, "问题请控制在 120 字以内")
        habit = state.habits[session["user"]["id"]] if session and scheme.lower() == "bearer" else None
        return ai_engine.assistant(question, public_stations(state, "all", "")["stations"], habit)
    if method == "GET" and reviews:
        return state.station_reviews(reviews[1])
    if method == "GET" and path == "/api/scan":
        return state.scan(query.get("code", [""])[0].strip())
    if method == "GET" and path == "/api/stations":
        mode = query.get("filter", ["all"])[0]
        if mode not in ("all", "no_queue", "low_price", "free_parking"):
            raise ApiError(400, "未知的筛选条件")
        return public_stations(state, mode, query.get("keyword", [""])[0].strip())
    if method == "POST" and path == "/api/auth/login":
        return state.login(body)

    enterprise = path.startswith("/api/enterprise/")
    customer = path.startswith(("/api/customer/", "/api/orders/")) or path == "/api/queue"
    revoke = re.fullmatch(r"/api/auth/sessions/([^/]+)/revoke", path)
    authed_common = revoke or path in ("/api/auth/me", "/api/auth/logout", "/api/auth/password",
                                      "/api/auth/sessions")
    is_reset = path == "/api/demo/reset"
    if not (enterprise or customer or authed_common or is_reset):
        raise ApiError(404, "接口不存在")
    if scheme.lower() != "bearer" or not session:
        raise ApiError(401, "请先登录或重新登录")
    user = session["user"]
    if is_reset:
        require_role(user, "hq_admin")
    if enterprise:
        require_role(user, "merchant", "ops", "hq_admin")
    if customer:
        require_role(user, "customer")

    if enterprise:
        station_path = re.fullmatch(r"/api/enterprise/stations/([^/]+)/(guide|reviews)", path)
        if station_path and station_path[2] == "guide" and method in ("GET", "POST"):
            return state.station_guide(user, station_path[1], body if method == "POST" else None)
        if station_path and station_path[2] == "reviews" and method == "GET":
            return state.station_reviews(station_path[1], user)
        reply = re.fullmatch(r"/api/enterprise/stations/([^/]+)/reviews/([^/]+)/(reply|ai-draft)", path)
        if reply and method == "POST":
            if reply[3] == "ai-draft":
                row = state.managed_review(user, reply[1], reply[2])
                return {"draft": ai_engine.review_draft(row, user["role"])}
            return state.reply_review(user, reply[1], reply[2], body)

    if method == "GET":
        if path == "/api/auth/me":
            return {"user": user}
        if path == "/api/auth/sessions":
            return state.devices(user, token)
        if path == "/api/customer/state":
            return state.customer_state(user["id"])
        if path == "/api/enterprise/dashboard":
            return dashboard(state, user)
        if path == "/api/enterprise/ai-insights":
            return ai_engine.collect_stats(state, dashboard(state, user))
        if path == "/api/enterprise/energy":
            return state.energy(user, query)
    if method == "POST":
        if is_reset:
            return state.reset()
        if path == "/api/auth/password":
            return state.change_password(user, body)
        if revoke:
            return state.revoke(user, revoke[1])
        if path == "/api/auth/logout":
            del state.sessions[token]
            return {"loggedOut": True}
        if path == "/api/queue":
            return state.queue(user, body)
        if path == "/api/orders/start":
            return state.start(user, body)
        if path == "/api/customer/wallet/topup":
            return state.topup(user["id"], body)
        if path == "/api/customer/settings":
            return state.update_settings(user, body)
        if path == "/api/customer/profile":
            return state.update_profile(user, body)
        if path == "/api/customer/habits":
            return state.save_habits(user["id"], body)
        if path == "/api/customer/report-fault":
            return state.report_fault(body)
        match = re.fullmatch(r"/api/orders/([^/]+)/review", path)
        if match:
            return state.rate_station(user["id"], match[1], body)
        match = re.fullmatch(r"/api/orders/([^/]+)/stop", path)
        if match:
            return state.stop(user["id"], match[1])
        if path == "/api/enterprise/withdrawals":
            return state.withdraw(user, body)
        for pattern, handler in (
            (r"stations/([^/]+)/price", state.change_price),
            (r"guns/([^/]+)/status", state.gun_status),
            (r"guns/([^/]+)/stop", state.stop_gun),
            (r"work-orders/([^/]+)/action", state.act_on_job),
            (r"withdrawals/([^/]+)/review", state.review),
        ):
            match = re.fullmatch("/api/enterprise/" + pattern, path)
            if match:
                return handler(user, match[1], body)
    raise ApiError(404, "接口不存在")


def encode(payload):
    return json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    server_version = "SuikaiCharging/4.0"

    def send_bytes(self, status, content, mime="application/json; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(content)

    def static_file(self, path):
        relative = path[1:].replace("\\", "/") if path != "/" else "index.html"
        if ".." in relative.split("/") or ":" in relative or relative.startswith("/"):
            raise ApiError(403, "禁止访问该路径")
        try:
            root = PUBLIC.resolve()
            target = (root / relative).resolve()
            if root != PUBLIC or root not in target.parents:
                raise ApiError(403, "禁止访问该路径")
            if not target.is_file():
                raise ApiError(404, "文件不存在")
            data = target.read_bytes()
        except (OSError, ValueError, RuntimeError):
            raise ApiError(404, "文件不存在") from None
        suffix = target.suffix.lower()
        if suffix in MIME:
            mime = MIME[suffix] + "; charset=utf-8"
        elif suffix in IMAGES:
            mime = IMAGES[suffix]
        else:
            mime = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self.send_bytes(200, data, mime)

    def read_body(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size < 0 or size > 1024 * 1024:
                raise ValueError
            body = json.loads(self.rfile.read(size).decode("utf-8")) if size else {}
            if not isinstance(body, dict):
                raise ValueError
            # 不允许单独的 UTF-16 代理项进入内存状态。
            encode(body)
            return body
        except (ValueError, RecursionError):
            raise ApiError(400, "请提交有效的 JSON 对象") from None

    def handle_request(self):
        try:
            url = urlsplit(self.path)
            path = unquote(url.path)
            if self.command in ("GET", "HEAD") and re.fullmatch(r"/api/station-photos/[a-f0-9]{32}\.jpg", path):
                # 发布后的照片公开可读，按内存键读取，不使用上传的文件名。
                with LOCK:
                    photo = self.server.state.photos.get(path)
                if photo is None:
                    raise ApiError(404, "场站照片已更新或不存在")
                return self.send_bytes(200, photo, "image/jpeg")
            if not path.startswith("/api/"):
                if self.command not in ("GET", "HEAD"):
                    raise ApiError(404, "接口不存在")
                return self.static_file(path)
            body = self.read_body() if self.command == "POST" else {}
            query = parse_qs(url.query)
            authorization = self.headers.get("Authorization", "")
            # 洞察是独立统计快照，外部摘要请求不能占用业务锁。
            with LOCK:
                result = route(self.server.state, self.command, path, query, authorization, body)
                if path != "/api/enterprise/ai-insights":
                    content = encode({"ok": True, "data": result})
            if path == "/api/enterprise/ai-insights":
                result = ai_engine.insights(result)
                content = encode({"ok": True, "data": result})
            self.send_bytes(200, content)
        except ApiError as exc:
            error = {"code": ERRORS[exc.status], "message": str(exc)}
            self.send_bytes(exc.status, encode({"ok": False, "error": error}))

    do_GET = do_HEAD = do_POST = handle_request


class ExclusiveHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"


def create_server(host: str = "127.0.0.1", port: int = 0):
    server = ExclusiveHTTPServer((host, port), Handler)
    with LOCK:
        server.state = State()
    return server


if __name__ == "__main__":
    env_port = os.environ.get("PORT")
    parser = argparse.ArgumentParser(description="穗开充电 · 广州公共充电与清分平台 Demo")
    parser.add_argument("--host", default="0.0.0.0" if env_port else "127.0.0.1")
    parser.add_argument("--port", type=int, default=int(env_port) if env_port else 8765)
    args = parser.parse_args()
    try:
        httpd = create_server(args.host, args.port)
    except OSError:
        probe_host = "127.0.0.1" if args.host in ("0.0.0.0", "") else args.host
        try:
            with urlopen(f"http://{probe_host}:{args.port}/", timeout=1.5) as resp:
                ok_v4 = resp.status == 200 and resp.headers.get("Server", "").startswith(Handler.server_version + " ")
        except Exception:
            ok_v4 = False
        if ok_v4:
            print(f"穗开充电 V4 已在运行中，请直接在浏览器访问 http://{probe_host}:{args.port}", flush=True)
            raise SystemExit(0)
        print(
            f"端口 {args.port} 已被旧版演示窗口或其他程序占用！请先关闭旧的黑色命令行窗口后再重新双击启动。",
            flush=True,
        )
        raise SystemExit(1)
    with httpd:
        stop_evt = threading.Event()

        def auto_meter_loop():
            while not stop_evt.wait(1.0):
                with LOCK:
                    httpd.state.advance_all()

        threading.Thread(target=auto_meter_loop, daemon=True).start()
        print(f"穗开充电服务已启动 http://{args.host}:{httpd.server_port}", flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop_evt.set()
