"""รัน: python -m unittest"""
import tempfile
import unittest
from itertools import product
from math import prod
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import lottery
from app import RATE_LIMIT, app, hits


def draw(first="123456", last2="99"):
    def group(numbers, price):
        return {"price": f"{price}.00", "number": [{"value": n} for n in numbers]}
    return {
        "first": group([first], 6000000), "near1": group(sorted(lottery.near(first)), 100000),
        "second": group([f"2{i:05}" for i in range(5)], 200000), "third": group([f"3{i:05}" for i in range(10)], 80000),
        "fourth": group([f"4{i:05}" for i in range(50)], 40000), "fifth": group([f"5{i:05}" for i in range(100)], 20000),
        "last3f": group(["123", "777"], 4000), "last3b": group(["456", "888"], 4000), "last2": group([last2], 2000),
    }


class LotteryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(setattr, lottery, "DB", lottery.DB)
        lottery.DB = Path(tmp.name) / "t.db"
        lottery._predict.cache_clear()
        lottery.init_db()
        hits.clear()
        self.add("2026-01-02", draw())
        self.add("2026-01-17", draw("000000", "56"))

    def add(self, date, data):
        con = lottery.sqlite3.connect(lottery.DB)
        with con:
            con.executemany("INSERT INTO result VALUES(?,?,?,?,?)", lottery.parse_draw(date, data))
        con.close()

    def wins(self, date, ticket):
        return sorted(w["price"] for w in lottery.check(date, ticket))

    def test_check(self):
        self.assertEqual(self.wins("2026-01-02", "123456"), [4000, 4000, 6000000])  # ถูกหลายรางวัลพร้อมกัน
        self.assertEqual(self.wins("2026-01-02", "123457"), [4000, 100000])
        self.assertEqual(self.wins("2026-01-02", "600099"), [2000])
        self.assertEqual(self.wins("2026-01-02", "456123"), [])  # หน้า/ท้ายสลับกันต้องไม่ถูก
        self.assertEqual(self.wins("2026-01-17", "999999"), [100000])  # ข้างเคียงของ 000000
        self.assertEqual(self.wins("2026-01-17", "000001"), [100000])

    def test_rejects_bad_draws(self):
        for bad in (draw(last2="199"), draw() | {"near1": draw("555555")["near1"]}, draw() | {"second": draw()["first"]}):
            with self.assertRaises(ValueError):
                lottery.parse_draw("2026-02-01", bad)

    def test_search_and_stats(self):
        self.assertEqual([r["prize"] for r in lottery.search("56")], ["เลขท้าย 2 ตัว", "รางวัลที่ 1"])
        by = {n["number"]: n for n in lottery.stats("last2")["numbers"]}
        self.assertEqual((len(by), by["99"]["count"], by["99"]["ago"], by["56"]["ago"], by["00"]["last"]), (100, 1, 1, 0, None))

    def test_top_numbers_matches_brute_force(self):
        w = [[1, 5, 2, 9, 3, 4, 7, 8, 6, 10], [3, 1, 4, 1, 5, 9, 2, 6, 5, 3], [2, 7, 1, 8, 2, 8, 1, 8, 2, 8]]
        brute = sorted((prod(w[i][d] / sum(w[i]) for i, d in enumerate(ds)) for ds in product(range(10), repeat=3)), reverse=True)
        for got, want in zip(lottery.top_numbers(w, 10), brute):
            self.assertAlmostEqual(got[1], want)

    def test_predict_refreshes_after_new_draw(self):
        before = lottery.predict("last2")
        self.add("2026-02-01", draw(last2="11"))
        self.assertNotEqual(before, lottery.predict("last2"))
        for prize in lottery.PRIZES:
            self.assertEqual(len({p["number"] for p in lottery.predict(prize)["picks"]}), 10)

    def test_value(self):
        v = lottery.value(10)
        self.assertEqual((v["cost"], round(v["back"], 6), round(v["net"], 6)), (800, 480, -320))

    def test_api_validates_input(self):
        web = TestClient(app)  # ไม่เปิด lifespan จึงไม่ต่อเน็ต
        self.assertEqual(web.get("/api/check?date=2026-01-02&ticket=123456&ticket=000000").json()[1]["wins"], [])
        for bad in ("check?date=2026-01-02&ticket=12345", "search?number=1", "stats?kind=x", "predict?prize=x", "value?tickets=0"):
            self.assertEqual(web.get("/api/" + bad).status_code, 422, bad)

    def test_rate_limit(self):
        web = TestClient(app)
        with patch("app.time.time", return_value=0):
            codes = [web.get("/api/value?tickets=1").status_code for _ in range(RATE_LIMIT + 1)]
            self.assertEqual((set(codes[:-1]), codes[-1]), ({200}, 429))
            self.assertEqual(web.get("/").status_code, 200)
        with patch("app.time.time", return_value=60):
            self.assertEqual(web.get("/api/value?tickets=1").status_code, 200)


if __name__ == "__main__":
    unittest.main()
