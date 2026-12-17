# -*- coding: utf-8 -*-
"""② 채널별 판매글 생성 (API 키 없이 동작하는 내장 템플릿 엔진).

4개 채널: 당근 비즈프로필 소식 / 스마트스토어·쿠팡 상세 / 밴드 예약글 / X·블로그
템플릿은 '있는 그대로의 사실'만 채우고, 과장·최상급 표현은 쓰지 않는다.
"""
import re

from . import filters
from .margin import _num, won

CATEGORY_HINTS = {
    "fruit": ("과일·농산물", "수령 후 냉장 보관하고 2~3일 안에 드시면 좋습니다.", "🧺"),
    "food": ("가공식품", "직사광선을 피해 서늘한 곳에 보관해 주세요.", "🍽️"),
    "fashion": ("패션·잡화", "세탁 표시를 확인해 주세요. 첫 세탁은 단독으로 부탁드립니다.", "👕"),
    "living": ("생활·주방", "사용 전 설명서를 한 번 확인해 주세요.", "🏠"),
    "beauty": ("뷰티", "사용 전 팔 안쪽에 소량 테스트해 보세요.", "💄"),
    "etc": ("기타", "상품 특성에 맞게 보관해 주세요.", "📦"),
}


def _lines(text):
    if not text:
        return []
    parts = re.split(r"[\n,;/·]", str(text))
    return [p.strip(" -•\t") for p in parts if p and p.strip(" -•\t")]


def _shorten(text, limit):
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rstrip()
    return cut + "…"


def _price_text(raw):
    if raw is None or raw == "":
        return "가격은 문의해 주세요"
    if isinstance(raw, str) and re.search(r"[가-힣a-zA-Z]", raw):
        return raw.strip()
    value = _num(raw, 0)
    return won(value) if value > 0 else "가격은 문의해 주세요"


def hashtags(payload):
    base = []
    name = payload.get("name", "")
    for token in re.split(r"[\s/\[\]()]+", name):
        token = re.sub(r"[^0-9A-Za-z가-힣]", "", token)
        if len(token) >= 2 and not token.isdigit():
            base.append(token)
    base += _lines(payload.get("keywords"))
    cat = CATEGORY_HINTS.get(payload.get("category", "etc"), CATEGORY_HINTS["etc"])[0]
    base += [cat.replace("·", ""), "동네가게", "무료배송"]
    seen, tags = set(), []
    for t in base:
        t = t.replace(" ", "")
        if t and t not in seen:
            seen.add(t)
            tags.append("#" + t)
    return tags[:10]


def weighted_len(text):
    """X(트위터) 기준 길이: 한글·이모지는 2, 영문·숫자는 1."""
    total = 0
    for ch in text or "":
        total += 2 if re.match(r"[가-힣ㄱ-ㅎㅏ-ㅣ\u3130-\u318F\uAC00-\uD7A3]", ch) else 1
        if ord(ch) > 0x1F000:
            total += 1
    return total


def _context(payload):
    cat_key = payload.get("category", "etc")
    if cat_key not in CATEGORY_HINTS:
        cat_key = "etc"
    cat_name, storage, emoji = CATEGORY_HINTS[cat_key]
    feats = _lines(payload.get("features"))
    if not feats:
        feats = ["상품 상태와 구성은 사진과 같이 준비했습니다."]
    return {
        "name": (payload.get("name") or "상품명을 입력하세요").strip(),
        "origin": (payload.get("origin") or "국산").strip(),
        "options": (payload.get("options") or "단일 옵션").strip(),
        "features": feats,
        "price": _price_text(payload.get("price")),
        "shipping": (payload.get("shipping") or "무료배송 (제주·도서산간 4,000원 별도)").strip(),
        "brand": (payload.get("brand") or "우리 가게").strip(),
        "quantity": (payload.get("quantity") or "").strip(),
        "pickup": (payload.get("pickup") or "").strip(),
        "band_time": (payload.get("band_time") or "오늘 저녁 8시").strip(),
        "pay_due": (payload.get("pay_due") or "당일 밤 11시").strip(),
        "link": (payload.get("link") or "").strip(),
        "storage": storage,
        "category": cat_name,
        "emoji": emoji,
        "feats_bullet": "\n".join(f"· {f}" for f in feats[:5]),
        "tags": " ".join(hashtags(payload)),
        "tag_list": hashtags(payload),
        "cat_key": cat_key,
    }


def _daangn(c):
    title = _shorten(f"[{c['brand']}] {c['name']} 입고", 40)
    pickup_line = c["pickup"] or "택배로 보내 드립니다"
    qty_line = (f"이번 회차는 {c['quantity']}만 준비했습니다. " if c["quantity"] else "")
    body = f"""{c['emoji']} {c['name']} 들어왔어요

{c['features'][0]}

✔ 상품: {c['name']}
✔ 원산지: {c['origin']}
✔ 옵션: {c['options']}
✔ 가격: {c['price']}
✔ 배송: {c['shipping']}
✔ 받는 방법: {pickup_line}

[이런 점이 좋아요]
{c['feats_bullet']}

{qty_line}수량이 넉넉하지 않아 준비한 만큼만 올려 둡니다.
보관은 {c['storage']}

궁금한 점은 댓글이나 채팅으로 편하게 남겨 주세요. 확인하는 대로 바로 답장드릴게요.

{c['tags']}"""
    notes = [
        "첫 문장에 동네(가게) 이름을 넣으면 노출이 좋아집니다.",
        "사진은 실물 3장 이상(전체·클로즈업·구성)을 권장합니다.",
        "외부 링크·전화번호는 넣지 않았습니다(제재 예방).",
    ]
    return {"id": "daangn", "label": "당근 비즈프로필 소식", "icon": "🥕",
            "title": title, "body": body, "limit": None, "notes": notes}


def _with_origin(c):
    """상품명에 이미 원산지가 들어 있으면 접두어를 또 붙이지 않는다."""
    if c["origin"] and c["origin"] in c["name"]:
        return c["name"]
    return f"[{c['origin']}] {c['name']}"


def _options_phrase(c):
    return c["options"].replace(" / ", "·").replace("/", "·")


def _store(c):
    title = _shorten(f"{_with_origin(c)} ({c['options']})", 90)
    feats_numbered = "\n".join(f"{i}) {f}" for i, f in enumerate(c["features"][:5], 1))
    body = f"""■ {c['name']}

{c['features'][0]} — {c['origin']}에서 {_options_phrase(c)} 구성으로 준비했습니다.

[이런 분께 좋아요]
· {c['origin']} 산지 상품을 찾으시는 분
· {c['options']} 구성을 원하시는 분
· 포장 상태까지 꼼꼼히 확인하고 받고 싶으신 분

[상품 정보]
· 상품명: {c['name']}
· 원산지: {c['origin']}
· 옵션·구성: {c['options']}
· 판매가: {c['price']}
· 배송: {c['shipping']}
· 보관 방법: {c['storage']}

[상품 특징]
{feats_numbered}

[배송 안내]
· 평일 오후 2시 이전 결제 건은 당일 출고를 목표로 합니다.
· 택배사 사정에 따라 1~2일 늦어질 수 있으며, 지연 시 먼저 연락드립니다.
· 제주·도서산간은 추가 배송비가 발생합니다.

[교환·환불 안내]
· 상품 이상 시 수령 후 24시간 이내에 사진과 함께 문의해 주세요.
· 신선식품은 단순 변심 반품이 제한될 수 있습니다(전자상거래법 제17조 제2항).
· 확인 후 교환 또는 환불로 처리해 드립니다.

[꼭 확인해 주세요]
· 사진은 촬영 환경에 따라 실제와 색감이 다를 수 있습니다.
· 옵션·수량을 주문 전에 한 번 더 확인해 주세요.

{c['tags']}"""
    notes = [
        "스마트스토어는 원산지·보관방법·포장단위를 필수 고지해야 합니다(본문에 포함).",
        "쿠팡은 카테고리별 필수 고지 4종(원산지·제조사·유통기한·보관)을 등록 화면에서도 입력하세요.",
        "가격은 마진 계산기 결과를 그대로 붙여 넣으면 100원 단위로 맞습니다.",
    ]
    return {"id": "store", "label": "스마트스토어·쿠팡 상세", "icon": "🛍️",
            "title": title, "body": body, "limit": None, "notes": notes}


def _band(c):
    title = _shorten(f"[예약] {c['band_time']} 오픈 · {c['name']}", 50)
    qty = c["quantity"] or "준비 수량"
    body = f"""안녕하세요, {c['brand']}입니다.

{c['band_time']}부터 {c['name']} 예약을 받습니다.
이번 회차는 {qty} 한정으로 준비했습니다.

■ 상품: {c['name']}
■ 원산지: {c['origin']}
■ 옵션: {c['options']}
■ 가격: {c['price']}
■ 배송: {c['shipping']}
■ 보관: {c['storage']}

■ 상품 설명
{c['feats_bullet']}

■ 예약 방법
1) 댓글에 "신청"과 함께 옵션·수량을 남겨 주세요.
2) 순서대로 확정 댓글을 달아 드립니다.
3) 확정 댓글 확인 후 {c['pay_due']}까지 입금해 주시면 마감됩니다.
4) 입금 순서대로 출고하며, 출고일은 댓글로 공지드립니다.

※ 미입금 예약은 다음 순번으로 넘어갑니다.
※ 취소·변경은 출고 전까지 댓글로 알려 주세요.
※ 상품 이상 시 수령 후 24시간 이내에 사진과 함께 말씀해 주세요.

{c['tags']}"""
    notes = [
        "예약글은 게시 후 상단 공지로 고정하면 확인이 빠릅니다.",
        "정확한 오픈 시각과 수량을 제목에 넣어야 댓글 순서 분쟁이 없습니다.",
        "전화번호·외부 링크는 넣지 않았습니다(밴드 도배 신고 예방).",
    ]
    return {"id": "band", "label": "밴드 예약글", "icon": "🎪",
            "title": title, "body": body, "limit": None, "notes": notes}


def _x(c):
    tag_line = " ".join(c["tag_list"][:4])
    link_line = c["link"] or "프로필 링크에서 확인"
    second = f"\n· {c['features'][1]}" if len(c["features"]) > 1 else ""
    base = f"""{c['emoji']} {c['name']} {c['price']}
· 원산지 {c['origin']}
· {c['options']}
· {c['features'][0]}{second}
{link_line}
{tag_line}"""
    limit = 280
    body = base
    trimmed = False
    if weighted_len(body) > limit:
        short_feats = _shorten(c["features"][0], 40)
        body = f"""{c['emoji']} {c['name']} {c['price']}
· {c['origin']} / {_shorten(c['options'], 20)}
· {short_feats}
{link_line}
{tag_line}"""
        trimmed = True
    wl = weighted_len(body)
    if wl > limit:
        body = _shorten(body, max(40, len(body) - (wl - limit) - 2))
        wl = weighted_len(body)
    notes = [
        f"X 기준 길이 {wl}/280 (한글은 2자로 계산).",
        "링크는 게시글 본문보다 프로필·고정글에 두면 도달이 좋습니다.",
        "쿠팡파트너스 등 제휴 링크를 쓸 때는 '이 게시물은 제휴 활동의 일환입니다' 문구를 꼭 넣으세요.",
    ]
    if trimmed:
        notes.insert(0, "280자에 맞춰 일부 문구를 줄였습니다.")
    return {"id": "x", "label": "X(트위터)", "icon": "𝕏",
            "title": None, "body": body, "limit": limit, "weighted": wl, "notes": notes}


def _blog(c):
    title = _shorten(f"{_with_origin(c)} 구매 전 확인할 점", 80)
    body = f"""{c['features'][0]}

{c['name']}을 찾다 보면 같은 상품인데도 가격과 구성이 제각각이라 고르기 어렵습니다. 이번 글에서는 {c['origin']}에서 온 {c['name']}을 기준으로 옵션, 배송, 보관 방법까지 한 번에 정리했습니다.

## 1. 어떤 상품인가요
· 원산지: {c['origin']}
· 구성: {c['options']}
특징
{c['feats_bullet']}

## 2. 고를 때 확인할 점
· 원산지 표시가 상품명과 상세페이지에 같이 있는지
· 옵션의 중량·수량이 실제 구성과 맞는지
· 출고일과 도착 예정일이 언제인지
· 교환·환불 기준이 몇 시간 이내인지

이 네 가지만 확인해도 같은 상품을 비싸게 사는 일은 줄어듭니다.

## 3. 가격과 옵션
| 옵션 | 가격 |
| --- | --- |
| {c['options']} | {c['price']} |

배송은 {c['shipping']}입니다. 주문 전에 옵션과 수량을 꼭 확인해 주세요.

## 4. 배송과 보관
· 평일 오후 2시 이전 결제 건은 당일 출고를 목표로 합니다.
· 도착 후 {c['storage']}
· 받으신 뒤 상태를 바로 확인해 주세요.

## 5. 교환·환불
· 상품 이상 시 수령 후 24시간 이내 사진과 함께 문의해 주세요.
· 신선식품은 단순 변심 반품이 제한될 수 있습니다(전자상거래법 제17조 제2항).
· 확인 후 교환 또는 환불로 처리해 드립니다.

## 6. 이런 분께
· {c['origin']} 산지 상품을 찾는 분
· {c['options']} 구성을 원하는 분
· 포장 상태까지 확인하고 받고 싶은 분

처음 주문하시는 분은 옵션 중량을 한 번 더 확인하시고, 받으신 날 바로 상태를 봐 주세요. 궁금한 점은 댓글이나 채팅으로 남겨 주시면 순서대로 답장드립니다.

{('구매 링크: ' + c['link']) if c['link'] else '구매는 프로필의 스토어 링크에서 가능합니다.'}

{(' '.join(c['tag_list'][:8]))}"""
    notes = [
        "블로그는 첫 문단에 검색 키워드(상품명+원산지)를 넣어야 상위 노출에 유리합니다.",
        "표는 스마트에디터에서 '표'로 다시 만들면 모바일에서 깔끔합니다.",
        "이미지 3~5장과 실제 촬영 후기를 넣으면 체류 시간이 늘어납니다.",
    ]
    return {"id": "blog", "label": "블로그", "icon": "📝",
            "title": title, "body": body, "limit": None, "notes": notes}


BUILDERS = [_daangn, _store, _band, _x, _blog]


def generate(payload):
    """템플릿 엔진으로 채널별 원고를 만든다. 금지표현 필터까지 적용해 돌려준다."""
    ctx = _context(payload)
    custom = payload.get("custom_banned") or []
    if isinstance(custom, str):
        custom = [w for w in re.split(r"[,\n]", custom)]
    channels = []
    all_findings = []
    for builder in BUILDERS:
        item = builder(ctx)
        ch_key = item["id"]
        body_res = filters.check(item["body"], channel=ch_key, custom_words=custom)
        title_res = filters.check(item["title"], channel=ch_key, custom_words=custom) if item["title"] else None
        item["body"] = body_res["text"]
        if title_res:
            item["title"] = title_res["text"]
        item["chars"] = len(item["body"])
        item["findings"] = (title_res["findings"] if title_res else []) + body_res["findings"]
        item["warnings"] = body_res["warnings"]
        item["stats"] = body_res["stats"]
        # 같은 표현이 여러 채널에서 잡히므로 채널별로만 남긴다
        all_findings.extend(item["findings"])
        channels.append(item)

    return {
        "ok": True,
        "mode": "template",
        "channels": channels,
        "summary": {
            "block": sum(1 for f in all_findings if f["level"] == "block"),
            "caution": sum(1 for f in all_findings if f["level"] == "caution"),
            "channels": len(channels),
        },
        "tags": hashtags(payload),
    }
