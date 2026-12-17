# -*- coding: utf-8 -*-
"""AI 고도화(선택). 사용자가 넣은 OpenAI/Gemini 키로만 호출한다.

- 키가 없거나 호출이 실패하면 내장 템플릿 결과를 그대로 돌려준다(핵심 기능은 항상 동작).
- 키는 이 PC의 config.json에만 저장하고 화면으로 다시 보내지 않는다.
"""
import json
import ssl
import time
import urllib.error
import urllib.request

from . import copies, filters, promo

PROVIDERS = {
    "openai": {
        "label": "OpenAI",
        "default_model": "gpt-4o-mini",
        "models": ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "o4-mini"],
        "key_hint": "sk-...",
        "key_url": "https://platform.openai.com/api-keys",
    },
    "gemini": {
        "label": "Google Gemini",
        "default_model": "gemini-2.0-flash",
        "models": ["gemini-2.0-flash", "gemini-2.5-flash", "gemini-1.5-flash"],
        "key_hint": "AIza...",
        "key_url": "https://aistudio.google.com/apikey",
    },
}

SYSTEM_COPY = (
    "너는 한국 온라인 셀러와 소상공인을 돕는 마케팅 카피라이터다. "
    "사실만 쓴다. 입력에 없는 성능·효능·순위·최저가·인증을 지어내지 않는다. "
    "표시광고법과 플랫폼 운영정책을 지킨다."
)


class AIError(Exception):
    def __init__(self, message, code="ai_error"):
        super().__init__(message)
        self.message = message
        self.code = code


def _post_json(url, body, headers, timeout=60):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json; charset=utf-8")
    for k, v in headers.items():
        req.add_header(k, v)
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as res:
            return json.loads(res.read().decode("utf-8", "ignore"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "ignore")[:500]
        msg = raw
        try:
            parsed = json.loads(raw)
            msg = (parsed.get("error") or {}).get("message") or raw
        except Exception:
            pass
        if e.code == 401:
            raise AIError("API 키가 거부되었습니다. 키를 다시 확인해 주세요.", "unauthorized")
        if e.code == 403:
            raise AIError("이 키로는 호출 권한이 없습니다(국가 제한·결제 미등록 등).", "forbidden")
        if e.code == 404:
            raise AIError("모델 이름을 찾을 수 없습니다. 모델명을 확인해 주세요.", "model_not_found")
        if e.code == 429:
            raise AIError("호출 한도를 넘었습니다. 잠시 뒤에 다시 시도해 주세요.", "rate_limited")
        raise AIError(f"API 오류 {e.code}: {msg}", "http_error")
    except urllib.error.URLError as e:
        raise AIError(f"네트워크 연결 실패: {getattr(e, 'reason', e)}", "network")
    except TimeoutError:
        raise AIError("응답 시간이 초과되었습니다. 잠시 뒤 다시 시도해 주세요.", "timeout")
    except json.JSONDecodeError:
        raise AIError("응답을 해석하지 못했습니다.", "bad_json")


def complete(provider, api_key, model, system, user, timeout=60):
    if provider not in PROVIDERS:
        raise AIError("지원하지 않는 AI 제공자입니다.", "bad_provider")
    if not api_key:
        raise AIError("API 키가 없습니다.", "no_key")
    model = model or PROVIDERS[provider]["default_model"]

    if provider == "openai":
        url = "https://api.openai.com/v1/chat/completions"
        body = {
            "model": model,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "temperature": 0.7,
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {api_key}"}
        try:
            data = _post_json(url, body, headers, timeout)
        except AIError as e:
            if e.code == "http_error" and "response_format" in str(e.message):
                body.pop("response_format", None)
                data = _post_json(url, body, headers, timeout)
            else:
                raise
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError):
            raise AIError("응답 형식이 예상과 다릅니다.", "bad_response")

    # gemini
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{model}:generateContent?key={api_key}")
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"},
    }
    data = _post_json(url, body, {}, timeout)
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError):
        blocked = (data.get("promptFeedback") or {}).get("blockReason")
        if blocked:
            raise AIError(f"요청이 안전 필터에 걸렸습니다({blocked}).", "blocked")
        raise AIError("응답 형식이 예상과 다릅니다.", "bad_response")


def parse_json(text):
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise AIError("AI가 JSON 형식으로 답하지 않았습니다.", "bad_json")
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError as e:
        raise AIError(f"AI 응답 JSON을 해석하지 못했습니다: {e}", "bad_json")


def test_key(provider, api_key, model=None, timeout=25):
    started = time.time()
    out = complete(provider, api_key, model, "JSON으로만 답한다.",
                   '{"ping": "pong"} 형식의 JSON만 출력해.', timeout=timeout)
    parsed = parse_json(out)
    return {
        "ok": True,
        "latency_ms": int((time.time() - started) * 1000),
        "model": model or PROVIDERS[provider]["default_model"],
        "echo": parsed.get("ping", ""),
    }


def _channel_prompt(payload):
    return f"""아래 상품 정보로 5개 채널 원고를 만들어 JSON으로만 답해.

[상품 정보]
- 상품명: {payload.get('name', '')}
- 원산지: {payload.get('origin', '')}
- 옵션: {payload.get('options', '')}
- 가격: {payload.get('price', '')}
- 배송: {payload.get('shipping', '무료배송 (제주·도서산간 4,000원 별도)')}
- 수량: {payload.get('quantity', '')}
- 특징: {payload.get('features', '')}
- 키워드: {payload.get('keywords', '')}
- 가게/브랜드명: {payload.get('brand', '')}
- 픽업 장소: {payload.get('pickup', '')}
- 예약 오픈 시각(밴드): {payload.get('band_time', '오늘 저녁 8시')}
- 링크: {payload.get('link', '')}

[규칙]
1) 입력에 없는 사실(인증, 순위, 효능, 수치, 후기)을 만들지 말 것.
2) '최저가, 1위, 최고, 완벽, 무농약, 유기농(인증 없이), 효능, 100%' 같은 표현 금지.
3) 당근·밴드 원고에는 전화번호와 외부 링크를 넣지 말 것.
4) 이모지는 채널당 3개 이하. 과장된 느낌표 반복 금지.
5) 당근: 동네 가게가 말하듯 친근하게, 500~800자. 제목 40자 이내.
6) 스마트스토어/쿠팡: 원산지·구성·배송·보관·교환환불을 포함한 상세 카피, 900~1500자.
7) 밴드: 예약 오픈 시각과 댓글 예약 방법, 입금 기한 안내가 들어간 예약글, 제목 40자 이내.
8) X: 280자(한글 2자 계산) 이내, 해시태그 3~4개.
9) 블로그: 검색 키워드가 들어간 제목과 소제목 5개 구조, 1000자 이상.
10) 한국어로만.

[출력 JSON 키 — 이 키들만 사용]
{{"daangn_title":"","daangn_body":"","store_title":"","store_body":"","band_title":"","band_body":"","x_body":"","blog_title":"","blog_body":""}}"""


def ai_channels(payload, cfg):
    raw = complete(cfg["provider"], cfg["api_key"], cfg.get("model"), SYSTEM_COPY,
                   _channel_prompt(payload), timeout=90)
    data = parse_json(raw)
    base = copies.generate(payload)  # 구조·안내문·기본값 재사용
    mapping = {
        "daangn": ("daangn_title", "daangn_body"),
        "store": ("store_title", "store_body"),
        "band": ("band_title", "band_body"),
        "x": (None, "x_body"),
        "blog": ("blog_title", "blog_body"),
    }
    used = 0
    custom = payload.get("custom_banned") or []
    if isinstance(custom, str):
        custom = [w for w in custom.split(",") if w.strip()]
    for ch in base["channels"]:
        keys = mapping.get(ch["id"])
        if not keys:
            continue
        t_key, b_key = keys
        new_body = (data.get(b_key) or "").strip()
        if not new_body:
            continue
        used += 1
        res = filters.check(new_body, channel=ch["id"], custom_words=custom)
        ch["body"] = res["text"]
        ch["findings"] = res["findings"]
        ch["warnings"] = res["warnings"]
        if t_key and (data.get(t_key) or "").strip():
            ch["title"] = filters.check(data[t_key].strip(), channel=ch["id"],
                                        custom_words=custom)["text"]
        ch["chars"] = len(ch["body"])
        if ch["id"] == "x":
            ch["weighted"] = copies.weighted_len(ch["body"])
        ch["ai"] = True
    base["mode"] = "ai"
    base["ai_used_channels"] = used
    return base


def _promo_prompt(payload, industry_label):
    return f"""아래 매장 정보로 홍보 문구를 만들어 JSON으로만 답해.

[매장 정보]
- 매장명: {payload.get('shop', '')}
- 업종: {industry_label}
- 강점: {payload.get('strengths', '')}
- 위치: {payload.get('location', '')}
- 영업시간: {payload.get('hours', '')}
- 주차: {payload.get('parking', '')}
- 문의: {payload.get('contact', '')}

[규칙]
1) 없는 사실(수상, 순위, 인증, 후기, 가격)을 만들지 말 것. 모르면 '문의'로 안내.
2) '최저가, 1위, 최고, 완벽, 보장, 부작용 없음' 금지.
3) 후기는 실제 고객 후기가 아니라 '홍보 예시'임이 드러나게 쓸 것.
4) 전화번호·계좌번호는 넣지 말 것.

[출력 JSON]
{{"qna":[{{"q":"질문","a":"답변"}}],"reviews":["후기형 예시1","후기형 예시2"],"info":"정보형 소식 1편"}}
Q&A는 5개, 각 답변은 2~4문장."""


def ai_promo(payload, cfg, industry_label):
    raw = complete(cfg["provider"], cfg["api_key"], cfg.get("model"), SYSTEM_COPY,
                   _promo_prompt(payload, industry_label), timeout=90)
    data = parse_json(raw)
    base = promo.generate(payload)
    custom = payload.get("custom_banned") or []
    if isinstance(custom, str):
        custom = [w for w in custom.split(",") if w.strip()]
    ad = bool(payload.get("ad_label", True))
    prefix = "(광고) " if ad else ""

    qna = data.get("qna") or []
    if isinstance(qna, list) and qna:
        new_blocks = []
        for i, item in enumerate(qna[:6], 1):
            q = str(item.get("q", "")).strip()
            a = str(item.get("a", "")).strip()
            if not q or not a:
                continue
            body = filters.check(prefix + f"Q. {q}\nA. {a}", custom_words=custom)
            new_blocks.append({"id": f"qna_{i}", "label": f"Q&A {i}", "kind": "qna",
                               "title": f"Q. {q}", "body": body["text"],
                               "findings": body["findings"], "warnings": body["warnings"],
                               "chars": len(body["text"]), "notes": []})
        if new_blocks:
            keep = [b for b in base["blocks"] if b["kind"] != "qna" or b["id"] == "qna_all"]
            base["blocks"] = new_blocks + keep
            base["mode"] = "ai"
    reviews = data.get("reviews") or []
    if isinstance(reviews, list) and reviews:
        idx = 0
        for b in base["blocks"]:
            if b["kind"] == "review" and idx < len(reviews):
                text = str(reviews[idx]).strip()
                if text:
                    body = filters.check(
                        prefix + f"[후기형 홍보 예시 · 실제 고객 후기가 아닙니다]\n{text}",
                        custom_words=custom)
                    b["body"] = body["text"]
                    b["findings"] = body["findings"]
                    b["chars"] = len(b["body"])
                    b["ai"] = True
                idx += 1
    info = str(data.get("info") or "").strip()
    if info:
        for b in base["blocks"]:
            if b["kind"] == "info":
                body = filters.check(prefix + info, custom_words=custom)
                b["body"] = body["text"]
                b["findings"] = body["findings"]
                b["chars"] = len(b["body"])
                b["ai"] = True
    return base
