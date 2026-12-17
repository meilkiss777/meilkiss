# -*- coding: utf-8 -*-
"""① 마진·판매가 계산기.

판매가(P)에서 수수료와 원가를 뺀 값이 목표 마진이 되도록 역산한다.
  순수익 = P - (공급가 + 내가 부담하는 배송비 + 부자재) - P*수수료율 - (과세 시) P/11
  목표 마진율은 '판매가 대비 순수익' 기준(국내 셀러 통상 기준)이며,
  공급가 대비 마크업률도 함께 보여 준다.
"""
from math import ceil, floor

UNIT_MODES = {"up": "올림", "down": "내림", "near": "반올림"}


def _num(value, default=0.0):
    """'18,600원' 같은 문자열도 숫자로 받아 준다."""
    if value is None or value == "":
        return default
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value)
    for junk in (",", " ", "원", "₩", "%"):
        text = text.replace(junk, "")
    try:
        return float(text)
    except ValueError:
        return default


def round_price(value, unit=100, mode="up"):
    unit = int(unit or 100)
    if unit <= 1:
        return int(round(value))
    if mode == "down":
        return int(floor(value / unit) * unit)
    if mode == "near":
        return int(round(value / unit) * unit)
    return int(ceil(value / unit) * unit)


def won(value):
    try:
        return f"{int(round(value)):,}원"
    except (TypeError, ValueError):
        return "-"


def calculate(payload):
    """payload: supply, shipping, extra, margin(%), fee(%), vat(bool), unit, round"""
    supply = max(0.0, _num(payload.get("supply"), 0))
    shipping = max(0.0, _num(payload.get("shipping"), 0))
    extra = max(0.0, _num(payload.get("extra"), 0))
    margin = _num(payload.get("margin"), 40)
    fee = _num(payload.get("fee"), 0)
    unit = _num(payload.get("unit"), 100)
    mode = payload.get("round") if payload.get("round") in UNIT_MODES else "up"
    vat = bool(payload.get("vat"))

    messages = []
    if supply <= 0:
        messages.append({"level": "warn", "text": "공급가를 입력하면 판매가가 계산됩니다."})
    if margin < 0 or fee < 0:
        return {"ok": False, "error": "마진율과 수수료율은 0 이상이어야 합니다."}
    if margin > 90 or fee > 90:
        return {"ok": False, "error": "마진율·수수료율은 90% 이하로 입력해 주세요."}

    vat_rate = 1 / 11 if vat else 0.0          # 판매가에 포함된 부가세(10%)
    take = (margin + fee) / 100.0 + vat_rate   # 판매가에서 빠지는 비율
    if take >= 0.98:
        return {
            "ok": False,
            "error": "목표 마진율과 수수료율의 합이 너무 큽니다(부가세 포함 98% 미만).",
        }

    cost = supply + shipping + extra
    price_raw = cost / (1 - take) if cost > 0 else 0
    price = round_price(price_raw, unit, mode)

    def at(p):
        fee_amount = p * fee / 100.0
        vat_amount = p * vat_rate
        net = p - cost - fee_amount - vat_amount
        return {
            "price": p,
            "fee_amount": round(fee_amount),
            "vat_amount": round(vat_amount),
            "net": round(net),
            "margin_actual": (net / p * 100) if p else 0.0,
            "markup_actual": (net / cost * 100) if cost else 0.0,
            "hit": net >= cost * margin / 100.0,
        }

    main = at(price)
    breakeven = round_price(cost / (1 - (fee / 100.0) - vat_rate), unit, "up") if cost > 0 else 0

    scenarios = []
    for m in (20, 30, 40, 50, 60, 70):
        p = round_price(cost / (1 - ((m + fee) / 100.0 + vat_rate)), unit, mode) if cost > 0 else 0
        r = at(p)
        scenarios.append({
            "margin": m,
            "price": p,
            "price_text": won(p),
            "net": r["net"],
            "net_text": won(r["net"]),
        })

    if cost > 0 and margin < 10:
        messages.append({
            "level": "warn",
            "text": "목표 마진이 10% 미만입니다. 반품·교환 1건이면 그 달 이익이 사라질 수 있어요.",
        })
    if cost > 0 and fee >= 15:
        messages.append({
            "level": "info",
            "text": "수수료율 15% 이상이면 판매가가 크게 올라갑니다. 마켓 요율표를 다시 확인해 보세요.",
        })
    if vat:
        messages.append({
            "level": "info",
            "text": "과세 사업자 기준으로 판매가에 포함된 부가세(10%)를 순수익에서 제외했습니다.",
        })

    return {
        "ok": True,
        "cost": round(cost),
        "cost_text": won(cost),
        "supply": round(supply),
        "price": price,
        "price_text": won(price),
        "price_raw": round(price_raw),
        "price_raw_text": won(price_raw),
        "net": main["net"],
        "net_text": won(main["net"]),
        "fee_amount": main["fee_amount"],
        "fee_text": won(main["fee_amount"]),
        "vat_amount": main["vat_amount"],
        "vat_text": won(main["vat_amount"]),
        "margin_actual": round(main["margin_actual"], 1),
        "markup_actual": round(main["markup_actual"], 1),
        "target_margin": margin,
        "fee": fee,
        "vat": vat,
        "unit": int(unit),
        "round_mode": UNIT_MODES[mode],
        "breakeven": breakeven,
        "breakeven_text": won(breakeven),
        "breakeven_net": at(breakeven)["net"],
        "scenarios": scenarios,
        "messages": messages,
    }


def presets():
    """마켓별 참고 수수료율. 실제 요율은 계약·카테고리에 따라 다르므로 '참고값'이다."""
    return [
        {"id": "daangn", "name": "당근 비즈프로필", "fee": 0.0,
         "note": "소식·채팅 거래 수수료 없음(결제 기능 미사용 기준)"},
        {"id": "band", "name": "네이버 밴드", "fee": 0.0,
         "note": "밴드 자체 수수료 없음(입금은 직접 확인)"},
        {"id": "smartstore", "name": "스마트스토어", "fee": 3.63,
         "note": "네이버쇼핑 유입 수수료 포함 참고값(2.0~3.63%)"},
        {"id": "coupang", "name": "쿠팡 (마켓플레이스)", "fee": 10.8,
         "note": "카테고리별 4~10.9% 참고값 — 계약서 요율 확인"},
        {"id": "bunjang", "name": "번개장터", "fee": 3.5,
         "note": "매너결제·광고 사용 시 참고값"},
        {"id": "custom", "name": "직접 입력", "fee": 0.0, "note": "계약 요율을 직접 넣으세요"},
    ]
