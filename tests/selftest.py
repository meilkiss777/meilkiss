# -*- coding: utf-8 -*-
"""자체 점검: python tests/selftest.py"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import ai, copies, filters, margin, promo  # noqa: E402


class TestMargin(unittest.TestCase):
    def test_target_margin_and_rounding(self):
        r = margin.calculate({"supply": 12400, "shipping": 3000, "extra": 500,
                              "margin": 40, "fee": 0, "unit": 100, "round": "up"})
        self.assertTrue(r["ok"])
        self.assertEqual(r["price"] % 100, 0)
        self.assertAlmostEqual(r["margin_actual"], 40.0, delta=0.7)
        self.assertGreaterEqual(r["net"], r["cost"] * 0.40)

    def test_fee_pushes_price_up(self):
        base = margin.calculate({"supply": 10000, "shipping": 0, "margin": 30, "fee": 0})
        with_fee = margin.calculate({"supply": 10000, "shipping": 0, "margin": 30, "fee": 10.8})
        self.assertGreater(with_fee["price"], base["price"])
        self.assertAlmostEqual(with_fee["margin_actual"], 30.0, delta=1.0)

    def test_breakeven_is_zero_profit(self):
        r = margin.calculate({"supply": 12400, "shipping": 3000, "margin": 40, "fee": 10})
        self.assertGreaterEqual(r["breakeven_net"], 0)
        lower = margin.calculate({"supply": 12400, "shipping": 3000, "margin": 40,
                                  "fee": 10, "unit": 100})
        self.assertLessEqual(lower["breakeven_net"], lower["price"])

    def test_vat_and_bad_input(self):
        r = margin.calculate({"supply": 10000, "margin": 30, "fee": 5, "vat": True})
        self.assertGreater(r["vat_amount"], 0)
        bad = margin.calculate({"supply": 10000, "margin": 95, "fee": 10})
        self.assertFalse(bad["ok"])

    def test_string_money(self):
        r = margin.calculate({"supply": "12,400원", "shipping": "3,000", "margin": "40"})
        self.assertEqual(r["cost"], 15400)


class TestFilters(unittest.TestCase):
    def test_forbidden_replaced(self):
        res = filters.check("국내 1위 최저가! 무농약 토마토 100% 만족", channel="none")
        for bad in ("1위", "최저가", "무농약"):
            self.assertNotIn(bad, res["text"])
        self.assertGreaterEqual(res["block_count"], 3)

    def test_phone_and_url_channel_rules(self):
        res = filters.check("문의 010-1234-5678 https://blog.naver.com/x", channel="daangn")
        self.assertNotIn("010-1234", res["text"])
        self.assertNotIn("http", res["text"])

    def test_custom_words(self):
        res = filters.check("이번 특가 상품", custom_words=["특가"])
        self.assertNotIn("특가", res["text"])

    def test_clean_text_untouched(self):
        text = "완숙 상태로 수확해 바로 보냅니다. 무료배송입니다."
        res = filters.check(text)
        self.assertEqual(res["text"], text)


class TestCopies(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "name": "완숙토마토 3kg", "origin": "경기 여주", "options": "3kg / 5kg",
            "price": "18600", "quantity": "50박스",
            "features": "완숙 수확\n당도 선별\n새벽 출고",
            "brand": "모아픽", "band_time": "오늘 저녁 8시", "category": "fruit",
        }

    def test_five_channels(self):
        r = copies.generate(self.payload)
        ids = [c["id"] for c in r["channels"]]
        self.assertEqual(ids, ["daangn", "store", "band", "x", "blog"])
        for c in r["channels"]:
            self.assertGreater(len(c["body"]), 80, c["id"])
            self.assertIn("완숙토마토", c["body"])

    def test_no_banned_words_in_output(self):
        r = copies.generate(self.payload)
        for c in r["channels"]:
            for bad in ("최저가", "1위", "무농약", "최고"):
                self.assertNotIn(bad, c["body"], c["id"])

    def test_x_length_limit(self):
        r = copies.generate(self.payload)
        x = [c for c in r["channels"] if c["id"] == "x"][0]
        self.assertLessEqual(copies.weighted_len(x["body"]), 280)

    def test_band_has_reservation_steps(self):
        r = copies.generate(self.payload)
        band = [c for c in r["channels"] if c["id"] == "band"][0]
        self.assertIn("예약 방법", band["body"])
        self.assertIn("오늘 저녁 8시", band["body"])

    def test_title_lengths(self):
        r = copies.generate(self.payload)
        for c in r["channels"]:
            if c["title"]:
                self.assertLessEqual(len(c["title"]), 90, c["id"])


class TestPromo(unittest.TestCase):
    def test_blocks_and_ads(self):
        r = promo.generate({"shop": "별빛모바일", "industry": "phone",
                            "strengths": "상담을 꼼꼼히\n보상판매 즉시 확인",
                            "hours": "평일 10:00~20:00", "ad_label": True})
        self.assertTrue(r["ok"])
        kinds = [b["kind"] for b in r["blocks"]]
        self.assertGreaterEqual(kinds.count("qna"), 6)  # 5개 + 한 편 완성본
        self.assertEqual(kinds.count("review"), 2)
        self.assertIn("실제 고객 후기가 아닙니다", r["blocks"][-2]["body"])
        for b in r["blocks"]:
            self.assertIn("(광고)", b["body"])
            self.assertNotIn("1위", b["body"])

    def test_all_industries(self):
        for key in promo.INDUSTRIES:
            r = promo.generate({"shop": "테스트가게", "industry": key})
            self.assertTrue(r["blocks"], key)


class TestAI(unittest.TestCase):
    def test_parse_json_with_fence(self):
        data = ai.parse_json('```json\n{"a": 1}\n```')
        self.assertEqual(data["a"], 1)

    def test_parse_json_invalid(self):
        with self.assertRaises(ai.AIError):
            ai.parse_json("그냥 문장")

    def test_missing_key_raises(self):
        with self.assertRaises(ai.AIError):
            ai.complete("openai", "", "gpt-4o-mini", "s", "u")


class TestExamples(unittest.TestCase):
    def test_examples_file(self):
        data = json.loads((ROOT / "examples.json").read_text("utf-8"))
        for ex in data["examples"]:
            if "payload" in ex:
                r = copies.generate(ex["payload"])
                self.assertEqual(len(r["channels"]), 5)
            if "promo" in ex:
                r = promo.generate(ex["promo"])
                self.assertTrue(r["blocks"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
