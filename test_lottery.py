"""รัน: python -m unittest"""
import json
import tempfile
import unittest
from datetime import date
from itertools import product
from math import prod
from pathlib import Path
from unittest.mock import patch

import lottery


def draw(first="123456", last2="99"):
    def group(numbers, price):
        return {"price": f"{price}.00", "number": [{"value": n} for n in numbers]}
    return {
        "first": group([first], 6000000), "near1": group(sorted(lottery.near(first)), 100000),
        "second": group([f"2{i:05}" for i in range(5)], 200000), "third": group([f"3{i:05}" for i in range(10)], 80000),
        "fourth": group([f"4{i:05}" for i in range(50)], 40000), "fifth": group([f"5{i:05}" for i in range(100)], 20000),
        "last3f": group(["123", "777"], 4000), "last3b": group(["456", "888"], 4000), "last2": group([last2], 2000),
    }


N3 = {
    "straight3": {"price": "5000.00", "number": [{"value": "456"}]},
    "shuffle3": {"price": "900.00", "number": [{"value": n} for n in ("465", "546", "564", "645", "654")]},
    "straight2": {"price": "600.00", "number": [{"value": "99"}]},
    "special": {"price": "200000.00", "number": [{"value": "456000000007"}]},
}


class LotteryTest(unittest.TestCase):
    def setUp(self):
        self.draws = {"2026-01-02": lottery.parse_draw(draw()), "2026-01-17": lottery.parse_draw(draw("000000", "56"))}

    def glo(self, results):
        """จำลอง GLO ให้ตอบตาม results; Exception = ดึงไม่ได้"""
        def post(path, body):
            if "Periods" in path:
                return {"result": [{"date": d} for d in results]}
            result = results["-".join((body["year"], body["month"], body["date"]))]
            if isinstance(result, Exception):
                raise result
            return {"result": result}
        return patch("lottery.post", post)

    def test_rejects_bad_draws(self):
        for bad in (draw(last2="199"), draw() | {"near1": draw("555555")["near1"]}, draw() | {"second": draw()["first"]}):
            with self.assertRaises(ValueError):
                lottery.parse_draw(bad)

    def test_n3_rejects_mismatch(self):
        for first, last2 in (("123457", "99"), ("123456", "98")):
            with self.assertRaises(ValueError):
                lottery.parse_n3(N3, first, last2)
        triple = {k: {"price": "100.00", "number": [{"value": n}] if n else []}
                  for k, n in (("straight3", "777"), ("shuffle3", None), ("straight2", "99"), ("special", "777000000001"))}
        self.assertEqual(len(lottery.parse_n3(triple, "123777", "99")), 3)  # เลขตองไม่มีสลับหลัก

    def test_sync_waits_for_matching_n3(self):
        # GLO ส่งข้อมูลทดสอบมาจริง งวดที่ N3 ยังไม่มา ไม่ครบ หรือไม่ตรง ต้องไม่ขึ้นเว็บ
        late_special = N3 | {"special": {"price": "0", "number": []}}
        for data, n3 in ((draw(), None), (draw(), late_special), (draw("605203", "01"), N3)):
            with self.glo({"2026-02-01": {"data": data, "n3": n3}}), self.assertLogs("lottery", "WARNING"):
                self.assertEqual(lottery.sync(self.draws), [])
            self.assertNotIn("2026-02-01", self.draws)
        with self.glo({"2026-02-01": {"data": draw(), "n3": N3}, "2024-10-16": {"data": draw()}}):  # งวดหลังออกก่อนมี N3
            self.assertEqual(lottery.sync(self.draws), [])
        self.assertEqual((len(self.draws["2026-02-01"]), len(self.draws["2024-10-16"])), (13, 9))

    def test_sync_reports_failed_draw_but_keeps_others(self):
        with self.glo({"2026-02-01": OSError("GLO ล่ม"), "2026-02-16": {"data": draw(), "n3": N3}}), self.assertLogs("lottery", "ERROR"):
            self.assertEqual(lottery.sync(self.draws), ["2026-02-01"])
        self.assertEqual(max(self.draws), "2026-02-16")

    def test_update_keeps_saved_draws_and_warns_when_stale(self):
        with tempfile.TemporaryDirectory() as tmp, patch("lottery.SITE_DATA", Path(tmp) / "data"), self.glo({}):
            lottery.export(self.draws)
            for today, ok in ((date(2026, 2, 6), True), (date(2026, 2, 7), False)):  # 20 และ 21 วันหลังงวดล่าสุด
                with patch("lottery.today", return_value=today), self.assertLogs("lottery"):
                    self.assertEqual(lottery.update(), ok)
            self.assertEqual(json.loads((lottery.SITE_DATA / "draws.json").read_bytes()), self.draws)
            self.assertEqual(sorted(p.name for p in lottery.SITE_DATA.iterdir()),
                             ["draws.json", "meta.json", "predict.json", "recent.json", "stats.json"])

    def test_near1_picks_are_unique(self):
        for i in range(5):  # ดันให้ 111115 กับ 111117 ติดอันดับ ซึ่งมี 111116 ร่วมกัน
            self.draws[f"2026-03-0{i + 1}"] = lottery.parse_draw(draw("111115"))
            self.draws[f"2026-04-0{i + 1}"] = lottery.parse_draw(draw("111117"))
        numbers = [p["number"] for p in lottery.predict(self.draws, "near1")["picks"]]
        self.assertIn("111116", numbers)
        self.assertEqual((len(numbers), len(set(numbers))), (10, 10))

    def test_stats(self):
        by = {n["number"]: n for n in lottery.stats(self.draws, "last2")["numbers"]}
        self.assertEqual((len(by), by["99"]["count"], by["99"]["ago"], by["56"]["ago"], by["00"]["last"]), (100, 1, 1, 0, None))

    def test_top_numbers_matches_brute_force(self):
        w = [[1, 5, 2, 9, 3, 4, 7, 8, 6, 10], [3, 1, 4, 1, 5, 9, 2, 6, 5, 3], [2, 7, 1, 8, 2, 8, 1, 8, 2, 8]]
        brute = sorted((prod(w[i][d] / sum(w[i]) for i, d in enumerate(ds)) for ds in product(range(10), repeat=3)), reverse=True)
        for got, want in zip(lottery.top_numbers(w, 10), brute):
            self.assertAlmostEqual(got[1], want)


if __name__ == "__main__":
    unittest.main()
