#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""셀러·소상공인 AI 마케팅 비서 — 의존성 없는 단일 서버.

실행:
    python server.py                # http://127.0.0.1:8787 (브라우저 자동 열기)
    python server.py --port 9000 --no-browser
    python server.py --host 0.0.0.0  # 같은 공유기 안의 다른 PC에서도 접속(주의)
"""
import argparse
import json
import os
import platform
import sys
import threading
import time
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from app import __version__, ai, copies, filters, margin, promo, store  # noqa: E402

APP_NAME = "셀러 AI 비서"
MAX_BODY = 2 * 1024 * 1024
STARTED = time.time()


def _err(message, code="bad_request", status=400):
    return {"ok": False, "error": message, "code": code}, status


def handle_generate(payload):
    name = (payload.get("name") or "").strip()
    if not name:
        return _err("상품명을 입력해 주세요.", "no_name")
    if len(name) > 200:
        return _err("상품명이 너무 깁니다(200자 이내).", "too_long")
    result = copies.generate(payload)
    result["ai_warning"] = None
    cfg = store.ai_config()
    if cfg and payload.get("use_ai", True):
        try:
            result = ai.ai_channels(payload, cfg)
            result["ai_warning"] = None
            result["ai_model"] = cfg.get("model") or ai.PROVIDERS[cfg["provider"]]["default_model"]
        except ai.AIError as e:
            result["ai_warning"] = f"{e.message} — 내장 템플릿 결과로 대신했습니다."
            result["ai_error_code"] = e.code
        except Exception as e:  # noqa: BLE001 - 어떤 오류도 서비스는 계속돼야 한다
            result["ai_warning"] = f"AI 호출 중 알 수 없는 오류({type(e).__name__}) — 템플릿 결과로 대신했습니다."
    elif cfg:
        result["ai_warning"] = None
    result["provider"] = store.public_config()["provider"]
    return result, 200


def handle_promo(payload):
    shop = (payload.get("shop") or "").strip()
    if not shop:
        return _err("매장명을 입력해 주세요.", "no_shop")
    result = promo.generate(payload)
    result["ai_warning"] = None
    cfg = store.ai_config()
    if cfg and payload.get("use_ai", True):
        label = promo.INDUSTRIES.get(payload.get("industry", "etc"),
                                     promo.INDUSTRIES["etc"])["label"]
        try:
            result = ai.ai_promo(payload, cfg, label)
            result["ai_model"] = cfg.get("model") or ai.PROVIDERS[cfg["provider"]]["default_model"]
        except ai.AIError as e:
            result["ai_warning"] = f"{e.message} — 내장 템플릿 결과로 대신했습니다."
            result["ai_error_code"] = e.code
        except Exception as e:  # noqa: BLE001
            result["ai_warning"] = f"AI 호출 중 알 수 없는 오류({type(e).__name__}) — 템플릿으로 대신했습니다."
    return result, 200


class Handler(BaseHTTPRequestHandler):
    server_version = "SellerAIAssistant/" + __version__
    protocol_version = "HTTP/1.1"

    # --- helpers -----------------------------------------------------
    def _send(self, body, status=200, content_type="application/json; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, obj, status=200):
        self._send(json.dumps(obj, ensure_ascii=False), status)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length > MAX_BODY:
            raise ValueError("요청이 너무 큽니다.")
        raw = self.rfile.read(length) if length else b"{}"
        if not raw.strip():
            return {}
        return json.loads(raw.decode("utf-8", "ignore"))

    def log_message(self, fmt, *args):
        if os.environ.get("SELLER_AI_VERBOSE"):
            sys.stderr.write("[%s] %s\n" % (self.log_date_time_string(), fmt % args))

    # --- routes ------------------------------------------------------
    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            page = BASE_DIR / "index.html"
            if not page.exists():
                return self._send("index.html을 찾을 수 없습니다.", 500, "text/plain; charset=utf-8")
            return self._send(page.read_bytes(), 200, "text/html; charset=utf-8")
        if path == "/favicon.ico":
            return self._send(b"", 204, "image/x-icon")
        if path == "/api/health":
            pub = store.public_config()
            return self._json({
                "ok": True,
                "app": APP_NAME,
                "version": __version__,
                "python": platform.python_version(),
                "platform": f"{platform.system()} {platform.release()}",
                "uptime_s": int(time.time() - STARTED),
                "ai": {"provider": pub["provider"], "has_key": pub["has_key"],
                       "model": pub["model"],
                       "active": pub["provider"] in ("openai", "gemini") and pub["has_key"]},
                "features": ["margin", "generate", "promo", "filter", "export"],
            })
        if path == "/api/config":
            return self._json({"ok": True, **store.public_config(),
                               "providers": ai.PROVIDERS,
                               "industries": [{"id": k, "label": v["label"], "emoji": v["emoji"]}
                                              for k, v in promo.INDUSTRIES.items()],
                               "categories": [{"id": k, "label": v[0], "emoji": v[2]}
                                              for k, v in copies.CATEGORY_HINTS.items()]})
        if path == "/api/presets":
            return self._json({"ok": True, "fees": margin.presets()})
        if path == "/api/examples":
            try:
                data = json.loads((BASE_DIR / "examples.json").read_text("utf-8"))
                ex = [e for e in data.get("examples", []) if e.get("payload")]
                return self._json({"ok": True, "examples": ex})
            except (OSError, json.JSONDecodeError):
                return self._json({"ok": True, "examples": []})
        return self._json({"ok": False, "error": "없는 주소입니다."}, 404)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            payload = self._body()
        except (ValueError, json.JSONDecodeError) as e:
            return self._json({"ok": False, "error": f"요청 형식이 잘못되었습니다: {e}"}, 400)
        try:
            if path == "/api/calc":
                result = margin.calculate(payload)
                return self._json(result, 200 if result.get("ok", True) else 400)
            if path == "/api/generate":
                result, status = handle_generate(payload)
                return self._json(result, status)
            if path == "/api/promo":
                result, status = handle_promo(payload)
                return self._json(result, status)
            if path == "/api/filter":
                text = payload.get("text") or ""
                res = filters.check(text, channel=payload.get("channel", "none"),
                                    custom_words=payload.get("custom_banned") or [],
                                    apply_fix=bool(payload.get("apply_fix", True)))
                return self._json({"ok": True, **res})
            if path == "/api/config":
                allowed = {k: payload[k] for k in
                           ("provider", "model", "api_key", "brand", "custom_banned")
                           if k in payload}
                if "provider" in allowed and allowed["provider"] not in ("none", "openai", "gemini"):
                    return self._json({"ok": False, "error": "지원하지 않는 제공자입니다."}, 400)
                store.save(allowed)
                return self._json({"ok": True, **store.public_config()})
            if path == "/api/ai/test":
                cfg = store.ai_config()
                provider = payload.get("provider") or (cfg or {}).get("provider")
                key = payload.get("api_key") or (cfg or {}).get("api_key")
                model = payload.get("model") or (cfg or {}).get("model")
                if not provider or provider == "none":
                    return self._json({"ok": False, "error": "AI 제공자를 먼저 선택해 주세요."}, 400)
                if not key:
                    return self._json({"ok": False, "error": "API 키를 먼저 입력해 주세요."}, 400)
                try:
                    return self._json({"ok": True, **ai.test_key(provider, key, model)})
                except ai.AIError as e:
                    return self._json({"ok": False, "error": e.message, "code": e.code}, 200)
            if path == "/api/export":
                blocks = payload.get("blocks") or []
                if not isinstance(blocks, list) or not blocks:
                    return self._json({"ok": False, "error": "저장할 문구가 없습니다."}, 400)
                safe = [{"label": str(b.get("label", ""))[:80],
                         "title": str(b.get("title", ""))[:200],
                         "body": str(b.get("body", ""))[:20000]} for b in blocks[:40]]
                out = store.save_export(str(payload.get("title") or "판매글")[:80], safe)
                return self._json({"ok": True, **out})
            return self._json({"ok": False, "error": "없는 주소입니다."}, 404)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            return self._json({"ok": False, "error": f"서버 오류: {type(e).__name__}: {e}"}, 500)


def serve(port, host, open_browser=True):
    httpd = None
    chosen = port
    for offset in range(0, 20):
        try:
            httpd = ThreadingHTTPServer((host, port + offset), Handler)
            chosen = port + offset
            break
        except OSError:
            continue
    if httpd is None:
        print(f"포트 {port}~{port + 19}을 모두 사용 중입니다. --port 로 다른 포트를 지정해 주세요.")
        return 1
    httpd.daemon_threads = True
    shown_host = "127.0.0.1" if host in ("0.0.0.0", "") else host
    url = f"http://{shown_host}:{chosen}/"
    print("=" * 58)
    print(f"  {APP_NAME} v{__version__}")
    print("=" * 58)
    print(f"  주소: {url}")
    print(f"  종료: Ctrl + C")
    print(f"  설정 파일: {store.CONFIG_PATH}")
    if host == "0.0.0.0":
        print("  ⚠ 같은 공유기의 다른 기기에서도 접속할 수 있습니다(사내망 공유 주의).")
    print("=" * 58)
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n종료합니다.")
    finally:
        httpd.server_close()
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=f"{APP_NAME} 서버")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8787)))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)
    return serve(args.port, args.host, open_browser=not args.no_browser)


if __name__ == "__main__":
    sys.exit(main())
