# -*- coding: utf-8 -*-
"""금지표현 필터.

표시·광고의 공정화에 관한 법률(거짓·과장, 최저가 비교)과
플랫폼(당근·밴드·스마트스토어·쿠팡) 운영정책에서 문제가 되는 표현을
안전한 표현으로 바꾸고, 바꾼 내역을 사용자에게 그대로 보여 준다.
"""
import re

# level: block = 반드시 바꿔야 하는 표현 / caution = 문맥에 따라 위험
RULES = [
    # --- 최저가·1위류 (표시광고법상 입증 없는 비교·최상급 표현) ---
    {"id": "lowest_price_guarantee", "level": "block", "pattern": r"최저가\s*보장|최저가격\s*보장|가격\s*보장제?",
     "replace": "합리적인 가격", "reason": "입증 없는 최저가 보장 표기는 표시광고법 위반 소지"},
    {"id": "lowest_price", "level": "block", "pattern": r"최저가|최저\s*가격|최저렴|가장\s*싼|제일\s*싼|업계\s*최저",
     "replace": "합리적인 가격", "reason": "비교 기준을 입증할 수 없는 최저가 표현"},
    {"id": "rank1", "level": "block", "pattern": r"판매\s*1위|매출\s*1위|업계\s*1위|국내\s*1위|전국\s*1위|1위\s*상품|베스트\s*1위|넘버\s*원|No\.?\s*1",
     "replace": "많이 찾는", "reason": "근거 자료 없이 순위·1위를 쓰면 거짓·과장 광고"},
    {"id": "rank_generic", "level": "caution", "pattern": r"\d+\s*위\s*(?:상품|제품|브랜드)|TOP\s*\d",
     "replace": None, "reason": "순위 표기는 근거(조사기관·기간)를 함께 밝혀야 함"},
    {"id": "best", "level": "caution", "pattern": r"최고\s*(?:품질|급|의)|최상급|최상의|최고봉|국내\s*유일|유일한|독점\s*판매",
     "replace": "좋은 품질의", "reason": "객관적 근거 없는 최상급·유일성 표현"},

    # --- 농산물·식품 (인증·효능) ---
    {"id": "no_pesticide", "level": "block", "pattern": r"무농약|무\s*농약|농약\s*제로|농약\s*안\s*쓴",
     "replace": "정성껏 기른", "reason": "무농약은 친환경 인증번호가 있어야만 표기 가능"},
    {"id": "organic", "level": "block", "pattern": r"유기농|오가닉",
     "replace": "자연 그대로 기른", "reason": "유기농은 유기인증(인증기관·번호) 없이 표기 불가"},
    {"id": "eco", "level": "caution", "pattern": r"친환경|에코|무항생제|GAP\s*인증|HACCP",
     "replace": None, "reason": "인증 명칭은 인증번호·기관을 함께 표기해야 함"},
    {"id": "health_claim", "level": "block",
     "pattern": r"항암|암\s*예방|치료\s*효과|치료에\s*좋|병이\s*낫|만병통치|특효|면역력?\s*(?:강화|증진|향상)|혈당\s*(?:저하|조절)|다이어트\s*(?:효과|보장)|체중\s*감량\s*보장",
     "replace": "건강한 식탁에", "reason": "식품에 질병 예방·치료 효능을 표시하면 식품표시광고법 위반"},
    {"id": "no_side_effect", "level": "block", "pattern": r"부작용\s*(?:이\s*)?없|100\s*%\s*(?:안전|천연|국산)|완전\s*무해",
     "replace": "안심하고 드실 수 있는", "reason": "절대적 안전 표현은 입증 불가"},

    # --- 가격·판촉 과장 ---
    {"id": "hype_discount", "level": "block",
     "pattern": r"파격\s*할인|반값\s*할인|반값|떨이|초특가|원가\s*이하|적자\s*판매|미친\s*가격|폭탄\s*세일",
     "replace": "특별한 가격", "reason": "허위 할인·원가 이하 표현은 거짓 광고"},
    {"id": "free_giveaway", "level": "caution", "pattern": r"무료\s*나눔|공짜\s*드림|0원\s*판매",
     "replace": "이벤트 진행", "reason": "무료 나눔은 플랫폼 정책상 별도 양식·신고가 필요"},
    {"id": "perfect", "level": "caution", "pattern": r"완벽한|완벽\s*보장|무조건|절대\s*(?:실패|후회)\s*없|100\s*%\s*만족|전액\s*환불\s*보장",
     "replace": "믿을 수 있는", "reason": "보장·단정 표현은 실제 조건과 다르면 문제"},

    # --- 연락처·외부 유도 (밴드·당근 제재 1순위) ---
    {"id": "phone", "level": "caution",
     "pattern": r"(?:01[016789])[-\s.]?\d{3,4}[-\s.]?\d{4}",
     "replace": "[채팅으로 문의]", "reason": "게시글 전화번호 노출은 스팸·외부거래 유도로 제재될 수 있음"},
    {"id": "landline", "level": "caution", "pattern": r"0\d{1,2}[-\s.]\d{3,4}[-\s.]\d{4}",
     "replace": "[매장으로 문의]", "reason": "게시글 연락처 노출은 플랫폼별 정책 확인 필요"},
    {"id": "kakao", "level": "caution",
     "pattern": r"(?:카톡|카카오톡|오픈채팅|텔레그램|라인)\s*(?:아이디|ID|id)?\s*[:：]?\s*[A-Za-z0-9_.\-]{3,}",
     "replace": "채팅으로 문의", "reason": "외부 메신저 유도는 플랫폼 외부거래 유도로 제재"},
    {"id": "account", "level": "caution",
     "pattern": r"(?:국민|신한|우리|하나|농협|카카오뱅크|토스뱅크|기업)\s*은행?\s*\d{2,6}[-\s]?\d{2,6}[-\s]?\d{4,8}",
     "replace": "[입금 계좌는 확정 댓글에서 안내]", "reason": "계좌번호 노출은 사기 오인·제재 위험"},

    # --- 금지 품목·정책 ---
    {"id": "medical_device", "level": "block", "pattern": r"의료기기|치료기|마사지기\s*효과|보조기\s*치료",
     "replace": "생활용품", "reason": "의료기기 효능 표시는 별도 허가 필요"},
    {"id": "replica", "level": "block", "pattern": r"이미테이션|짝퉁|레플리카|A\s*급\s*복제|정품\s*아님",
     "replace": "", "reason": "위조·모조품 판매는 플랫폼 영구 제재 대상"},
    {"id": "brand_claim", "level": "caution", "pattern": r"정품\s*(?:보증|100)|본사\s*직영|공식\s*파트너",
     "replace": "정식 유통 경로로 받은", "reason": "정품·공식 여부는 증빙이 있어야 표기 가능"},
]

CHANNEL_RULES = {
    "daangn": [
        {"id": "url_daangn", "level": "caution", "pattern": r"https?://\S+",
         "replace": "[링크는 프로필에서 확인]", "reason": "당근 소식의 외부 링크는 노출 제한·제재 대상"},
    ],
    "band": [
        {"id": "url_band", "level": "caution", "pattern": r"https?://\S+",
         "replace": "[링크는 프로필에서 확인]", "reason": "밴드 게시글 외부 링크는 도배·광고로 신고되기 쉬움"},
    ],
}

_COMPILED = [(r, re.compile(r["pattern"], re.IGNORECASE)) for r in RULES]
_COMPILED_CH = {k: [(r, re.compile(r["pattern"], re.IGNORECASE)) for r in v]
                for k, v in CHANNEL_RULES.items()}

EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E0-\U0001F1FF\u2b50\u2705\u274c\u2757\u2764]"
)


def _apply(text, compiled, custom_words, findings):
    for rule, rx in compiled:
        matches = rx.findall(text)
        if not matches:
            continue
        count = len(matches)
        if rule["replace"] is None:
            findings.append({
                "id": rule["id"], "word": matches[0], "count": count,
                "level": rule["level"], "reason": rule["reason"], "replaced_with": None,
            })
            continue
        text = rx.sub(rule["replace"], text)
        findings.append({
            "id": rule["id"], "word": matches[0], "count": count,
            "level": rule["level"], "reason": rule["reason"], "replaced_with": rule["replace"],
        })
    for word in custom_words:
        if not word:
            continue
        rx = re.compile(re.escape(word), re.IGNORECASE)
        count = len(rx.findall(text))
        if count:
            text = rx.sub("○○", text)
            findings.append({
                "id": "custom", "word": word, "count": count, "level": "block",
                "reason": "직접 지정한 금지어", "replaced_with": "○○",
            })
    return text


def check(text, channel="none", custom_words=None, apply_fix=True):
    """본문을 검사(및 안전 표현으로 치환)하고 결과를 돌려준다."""
    text = text or ""
    custom_words = [w.strip() for w in (custom_words or []) if w and w.strip()]
    findings = []
    original = text
    out = _apply(text, _COMPILED, custom_words, findings)
    for rule, rx in _COMPILED_CH.get(channel, []):
        matches = rx.findall(out)
        if not matches:
            continue
        out = rx.sub(rule["replace"], out)
        findings.append({
            "id": rule["id"], "word": matches[0], "count": len(matches),
            "level": rule["level"], "reason": rule["reason"], "replaced_with": rule["replace"],
        })

    warnings = []
    emojis = len(EMOJI_RE.findall(out))
    exclaims = out.count("!") + out.count("~")
    if emojis >= 8:
        warnings.append(f"이모지 {emojis}개 — 5개 이하로 줄이면 스팸 필터에 덜 걸립니다.")
    if exclaims >= 8:
        warnings.append(f"느낌표·물결 {exclaims}개 — 반복 부호는 도배로 보일 수 있어요.")
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    if len(lines) >= 6 and len(set(lines)) < len(lines) / 2:
        warnings.append("같은 문장이 반복됩니다. 반복 문구는 도배로 신고될 수 있어요.")
    if re.search(r"(.)\1{5,}", out):
        warnings.append("같은 글자를 6번 이상 반복한 구간이 있습니다.")

    return {
        "text": out if apply_fix else original,
        "changed": out != original,
        "findings": findings,
        "block_count": sum(1 for f in findings if f["level"] == "block"),
        "caution_count": sum(1 for f in findings if f["level"] == "caution"),
        "warnings": warnings,
        "stats": {
            "chars": len(out),
            "chars_no_space": len(re.sub(r"\s", "", out)),
            "lines": len(lines),
            "emojis": emojis,
        },
    }
