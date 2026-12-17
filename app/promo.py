# -*- coding: utf-8 -*-
"""③ 자영업자(폰매장·식당·매장) 안전 홍보 Q&A 생성기.

실제 후기를 지어내지 않는다. Q&A·정보형은 사실을 묻고 답하는 형식으로,
후기형은 '홍보 예시'임을 본문과 안내에 분명히 밝힌다.
"""
import re

from . import filters
from .copies import hashtags, _shorten

INDUSTRIES = {
    "phone": {
        "label": "휴대폰·통신 매장",
        "emoji": "📱",
        "questions": [
            ("기기변경과 번호이동은 어떻게 다른가요?",
             "기기변경은 쓰던 번호 그대로 기기만 바꾸는 것이고, 번호이동은 통신사를 옮기면서 번호를 가져가는 것입니다. "
             "두 경우 지원 조건이 달라서, 방문하실 때 현재 통신사와 쓰신 기간을 알려 주시면 조건을 한 번에 비교해 드립니다."),
            ("공시지원금과 선택약정 중 어떤 게 유리한가요?",
             "요금제와 쓰시는 기간에 따라 달라집니다. 두 조건을 같은 화면에서 계산해 드리고, "
             "총 납부 금액 기준으로 비교해 드리니 결정은 천천히 하셔도 됩니다."),
            ("중고 기기 보상판매도 되나요?",
             "네, 상태를 확인한 뒤 보상 금액을 안내드립니다. 액정·배터리 상태에 따라 금액이 달라지고, "
             "매장에서 확인 후 바로 정산해 드립니다."),
            ("개통은 얼마나 걸리나요?",
             "보통 20~30분 정도 걸립니다. 기존 기기 데이터 이전까지 원하시면 조금 더 여유를 두고 방문해 주세요."),
            ("수리나 AS도 맡길 수 있나요?",
             "네. 증상 확인 후 수리 가능 여부와 예상 비용을 먼저 안내드리고, 진행 여부를 결정하신 뒤 작업합니다."),
        ],
        "tips": [
            "지원금·요금제 조건은 수시로 바뀝니다. '오늘 기준'임을 밝히고 확정 표현은 피하세요.",
            "번호이동 지원금을 실제보다 높게 안내하면 통신사 제재·과태료 대상입니다.",
            "'최저가', '공짜폰' 같은 표현은 쓰지 않았습니다.",
        ],
    },
    "food": {
        "label": "식당·카페",
        "emoji": "🍲",
        "questions": [
            ("예약 없이 방문해도 되나요?",
             "네, 예약 없이도 방문하실 수 있습니다. 다만 주말과 저녁 시간대는 대기할 수 있어 "
             "단체라면 미리 연락 주시면 자리를 준비해 두겠습니다."),
            ("주차는 어떻게 하나요?",
             "매장 인근 주차 공간을 안내드립니다. 차량 번호를 말씀해 주시면 정산 때 함께 처리해 드립니다."),
            ("단체석이 있나요?",
             "단체 손님을 위한 자리를 따로 준비하고 있습니다. 인원과 시간을 알려 주시면 배치를 미리 잡아 두겠습니다."),
            ("포장이나 배달도 가능한가요?",
             "포장 가능합니다. 조리 시간이 걸리니 방문 전에 미리 주문해 주시면 바로 받으실 수 있습니다."),
            ("재료는 어디서 오나요?",
             "국내산 재료를 중심으로 사용하고, 원산지는 매장 안과 메뉴판에 표시해 두었습니다. "
             "알레르기 성분은 주문 전에 말씀해 주세요."),
        ],
        "tips": [
            "메뉴 사진과 가격은 실제 판매 중인 것만 올려 주세요(표시광고법).",
            "'맛집 1위', '줄 서는 집' 같은 표현은 근거가 없으면 쓰지 않았습니다.",
            "식품 효능(다이어트·건강) 표현은 넣지 않았습니다.",
        ],
    },
    "beauty": {
        "label": "미용·네일·피부",
        "emoji": "💇",
        "questions": [
            ("예약은 어떻게 하나요?",
             "채널 메시지나 매장으로 예약하실 수 있습니다. 원하시는 시술과 소요 시간을 알려 주시면 "
             "여유 있는 시간대로 잡아 드립니다."),
            ("시술 시간은 얼마나 걸리나요?",
             "시술 종류에 따라 다릅니다. 상담 때 예상 시간을 먼저 말씀드리고, 다음 일정이 있으시면 그에 맞춰 안내드립니다."),
            ("디자이너를 지정할 수 있나요?",
             "네, 가능합니다. 지정 예약은 시간이 더 필요할 수 있어 미리 말씀해 주시면 좋습니다."),
            ("주말에도 예약되나요?",
             "주말 예약을 받고 있습니다. 오전 시간대가 비교적 여유롭습니다."),
            ("시술 후 불편하면 어떻게 하나요?",
             "시술 후 7일 이내에 말씀해 주시면 상태를 확인하고 보완해 드립니다. 방문 전 연락 주시면 대기 없이 안내드립니다."),
        ],
        "tips": [
            "전후 사진은 고객 동의를 받은 것만 사용하세요(초상권).",
            "가격 할인은 조건(기간·횟수)을 함께 적어야 분쟁이 없습니다.",
            "'부작용 없음', '완벽한 시술' 같은 단정 표현은 빼 두었습니다.",
        ],
    },
    "retail": {
        "label": "소매·생활용품 매장",
        "emoji": "🏪",
        "questions": [
            ("영업시간이 어떻게 되나요?",
             "매장 영업시간은 채널 공지와 매장 앞 안내문에 적어 두었습니다. 공휴일은 조금 달라질 수 있습니다."),
            ("재고 확인이 가능한가요?",
             "채널 메시지로 문의해 주시면 확인 후 바로 답장드립니다. 인기 상품은 입고 문의를 남겨 주시면 도착 시 알려드립니다."),
            ("교환·환불은 어떻게 되나요?",
             "미사용 상품은 영수증과 함께 7일 이내 교환·환불이 가능합니다. 개봉 후 사용한 상품은 제한될 수 있습니다."),
            ("배송도 해 주시나요?",
             "가까운 지역은 배송을 도와드리고, 그 외 지역은 택배로 보내 드립니다. 무게와 지역에 따라 비용이 달라집니다."),
            ("카드 결제와 현금영수증이 되나요?",
             "카드 결제와 현금영수증 모두 가능합니다. 필요하시면 계산할 때 말씀해 주세요."),
        ],
        "tips": [
            "가격표는 실제 판매가와 같아야 합니다(이중 가격 표시 금지).",
            "품절 상품을 판매 중으로 올려 두면 신뢰도가 떨어집니다.",
            "'최저가' 대신 '합리적인 가격'으로 표현했습니다.",
        ],
    },
    "service": {
        "label": "수리·세탁·생활 서비스",
        "emoji": "🔧",
        "questions": [
            ("수리는 얼마나 걸리나요?",
             "증상에 따라 다르지만 대부분 당일에서 2일 안에 마칩니다. 부품이 필요하면 예상 기간을 먼저 안내드립니다."),
            ("가격은 언제 알 수 있나요?",
             "맡기실 때 증상을 확인하고 예상 비용을 먼저 말씀드립니다. 진행 동의 후에 작업을 시작합니다."),
            ("맡길 때 무엇을 준비해야 하나요?",
             "제품과 함께 구성품(케이블·케이스 등)을 챙겨 주시면 확인이 빠릅니다. 보증서가 있으면 함께 주세요."),
            ("작업 후에도 문제가 생기면 어떻게 하나요?",
             "작업 후 30일 이내에 같은 증상이면 다시 확인해 드립니다. 방문 전에 연락 주시면 대기 없이 안내드립니다."),
            ("픽업·방문 수거도 되나요?",
             "가까운 지역은 방문 수거가 가능합니다. 채널 메시지로 주소와 시간을 남겨 주시면 맞춰 가겠습니다."),
        ],
        "tips": [
            "수리 후 보증 기간을 명시하면 재방문이 늘어납니다.",
            "예상 비용과 실제 비용이 다르면 사전에 반드시 연락하세요.",
            "'무조건 무료' 같은 표현은 넣지 않았습니다.",
        ],
    },
    "academy": {
        "label": "학원·교습소·클래스",
        "emoji": "📚",
        "questions": [
            ("체험 수업이 있나요?",
             "네, 부담 없이 들어볼 수 있는 체험 수업을 운영합니다. 아이의 수준을 먼저 확인하고 반을 정합니다."),
            ("수업 시간은 어떻게 되나요?",
             "학년과 반에 따라 시간이 나뉩니다. 상담 때 아이 일정에 맞는 반을 함께 찾아 드립니다."),
            ("레벨 테스트가 필요한가요?",
             "처음 오시면 짧은 진단을 합니다. 결과를 바탕으로 시작 지점을 정하고, 학부모님께 그대로 설명드립니다."),
            ("교재비와 추가 비용이 있나요?",
             "수강료와 교재비를 따로 안내드립니다. 그 외 추가 비용은 발생하지 않으며, 상담 때 서면으로 알려드립니다."),
            ("셔틀 운행을 하나요?",
             "운행 노선과 시간을 안내드립니다. 거주 지역을 말씀해 주시면 이용 가능 여부를 확인해 드립니다."),
        ],
        "tips": [
            "학원 광고는 '성적 보장', '합격 보장' 표현이 금지됩니다.",
            "수강료는 총액과 납부 방식을 함께 표기하세요.",
            "학부모 후기는 실제 작성자 동의 없이 쓰지 마세요.",
        ],
    },
    "etc": {
        "label": "기타 매장·서비스",
        "emoji": "🧾",
        "questions": [
            ("영업시간과 휴무일을 알려 주세요.",
             "영업시간은 채널 공지에 안내하고 있습니다. 휴무일은 매장 사정에 따라 달라질 수 있어 방문 전에 확인해 주세요."),
            ("예약이나 상담이 필요한가요?",
             "예약 없이도 방문하실 수 있고, 미리 예약하시면 대기 없이 진행됩니다."),
            ("위치는 어디인가요?",
             "채널 프로필의 위치 안내를 확인해 주세요. 주차가 필요하시면 미리 말씀해 주시면 안내드립니다."),
            ("결제 수단은 무엇이 있나요?",
             "카드와 현금 모두 가능하며, 현금영수증도 발급됩니다."),
            ("교환·환불 규정은 어떻게 되나요?",
             "결제일로부터 7일 이내, 미사용 상태에서 교환·환불이 가능합니다. 자세한 기준은 매장에 안내되어 있습니다."),
        ],
        "tips": [
            "매장에서 실제로 안내하는 내용과 다른 문구는 지워 주세요.",
            "가격·영업시간은 바뀌면 바로 수정하세요.",
        ],
    },
}


def _lines(text):
    if not text:
        return []
    return [p.strip(" -•\t") for p in re.split(r"[\n,;/·]", str(text)) if p.strip(" -•\t")]


def _tags(shop, industry_label):
    label_parts = [p for p in re.split(r"[·\s]+", industry_label) if len(p) >= 2]
    tags = hashtags({"name": shop, "keywords": ",".join(label_parts), "category": "etc"})
    return [t for t in tags if t not in ("#기타", "#무료배송")][:8]


def _fill(template, ctx):
    return template.format(**ctx)


def generate(payload):
    shop = (payload.get("shop") or "우리 가게").strip()
    key = payload.get("industry", "etc")
    if key not in INDUSTRIES:
        key = "etc"
    meta = INDUSTRIES[key]
    strengths = _lines(payload.get("strengths")) or ["정직하게 안내하고, 방문 전 문의에 바로 답장합니다."]
    strength = strengths[0]
    hours = (payload.get("hours") or "").strip()
    location = (payload.get("location") or "").strip()
    parking = (payload.get("parking") or "").strip()
    contact = (payload.get("contact") or "").strip()
    ad = bool(payload.get("ad_label", True))
    custom = payload.get("custom_banned") or []
    if isinstance(custom, str):
        custom = re.split(r"[,\n]", custom)

    ctx = {
        "shop": shop,
        "strength": strength,
        "hours": hours or "채널 공지 참고",
        "location": location or "프로필의 위치 안내 참고",
        "parking": parking or "인근 주차 공간 안내",
        "contact": contact or "채널 메시지",
    }

    blocks = []
    prefix = "(광고) " if ad else ""
    for i, (q, a) in enumerate(meta["questions"], 1):
        blocks.append({
            "id": f"qna_{i}", "label": f"Q&A {i}", "kind": "qna",
            "title": f"Q. {q}",
            "body": prefix + f"Q. {q}\nA. {_fill(a, ctx)}",
            "notes": [],
        })

    # 한 편으로 묶은 완성본 (당근 소식·밴드·블로그에 그대로)
    joined = [f"{prefix}[{shop}] 자주 묻는 질문 {len(meta['questions'])}가지",
              "",
              f"{shop}에 오시기 전에 많이 물어보시는 내용을 정리했습니다. "
              f"{'영업시간은 ' + hours + '입니다. ' if hours else ''}"
              f"{'위치는 ' + location + '입니다. ' if location else ''}"
              f"더 궁금한 점은 {contact}으로 남겨 주세요.",
              ""]
    for i, (q, a) in enumerate(meta["questions"], 1):
        joined.append(f"Q{i}. {q}")
        joined.append(f"A. {_fill(a, ctx)}")
        joined.append("")
    joined.append(" ".join(_tags(shop, meta["label"])))
    blocks.append({
        "id": "qna_all", "label": "Q&A 한 편 완성본", "kind": "qna",
        "title": f"[{shop}] 자주 묻는 질문 정리",
        "body": "\n".join(joined),
        "notes": ["당근 소식·밴드 공지·블로그에 그대로 올릴 수 있는 버전입니다."],
    })

    # 후기형 예시 — 실제 후기가 아님을 본문 첫 줄에 표시
    review_seed = strengths[:3]
    reviews = [
        (f"{shop} 다녀왔습니다. {review_seed[0]} "
         f"{('위치는 ' + location + ' 쪽이라 찾기 쉬웠어요. ') if location else ''}"
         f"다음에도 여기로 올게요."),
        (f"오늘 {shop}에서 안내받고 왔어요. {review_seed[-1]} "
         f"{('영업시간이 ' + hours + '이라 퇴근 후에도 들르기 좋았습니다. ') if hours else ''}"
         f"궁금한 건 미리 물어보고 가시면 편해요."),
    ]
    for i, text in enumerate(reviews, 1):
        blocks.append({
            "id": f"review_{i}", "label": f"후기형 예시 {i}", "kind": "review",
            "title": "후기형 홍보 예시",
            "body": prefix + f"[후기형 홍보 예시 · 실제 고객 후기가 아닙니다]\n{text}",
            "notes": [
                "실제 후기처럼 게시하면 표시광고법·플랫폼 정책 위반입니다.",
                "직접 쓴 체험 글이라면 본문 첫 줄에 '(광고)' 또는 '업체로부터 제공받아 작성'을 넣으세요.",
            ],
        })

    # 정보형 소식 1편
    info_body = f"""{prefix}{meta['emoji']} {shop} 안내

{strength}

· 영업시간: {hours or '채널 공지 확인'}
· 위치: {location or '프로필 위치 안내 확인'}
· 주차: {parking or '방문 전 문의'}
· 문의: {contact or "채널 메시지"}

{' '.join(_tags(shop, meta['label']))}"""
    blocks.append({
        "id": "info", "label": "정보형 소식", "kind": "info",
        "title": f"[{shop}] 영업 안내",
        "body": info_body,
        "notes": ["매장 정보가 바뀌면 이 글만 고쳐서 다시 올리면 됩니다."],
    })

    warnings = list(meta["tips"])
    findings = []
    for b in blocks:
        res = filters.check(b["body"], channel="none", custom_words=custom)
        b["body"] = res["text"]
        b["findings"] = res["findings"]
        b["warnings"] = res["warnings"]
        b["chars"] = len(b["body"])
        findings.extend(res["findings"])
    if findings:
        warnings.insert(0, "금지·주의 표현이 있어 안전한 표현으로 바꿨습니다. 아래 내역을 확인해 주세요.")

    return {
        "ok": True,
        "mode": "template",
        "industry": {"id": key, "label": meta["label"], "emoji": meta["emoji"]},
        "blocks": blocks,
        "warnings": warnings,
        "summary": {
            "block": sum(1 for f in findings if f["level"] == "block"),
            "caution": sum(1 for f in findings if f["level"] == "caution"),
        },
        "tags": _tags(shop, meta["label"]),
    }
