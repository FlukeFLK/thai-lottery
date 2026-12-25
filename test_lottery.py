"""รัน: python -m unittest"""
import tempfile
import unittest
from itertools import product
from math import prod
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import lottery
from app import RATE_LIMIT, STATIC, app, hits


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
        return sorted(w["price"] for w in lottery.check(date, [ticket])[0]["wins"])

    def test_check(self):
        self.assertEqual(self.wins("2026-01-02", "123456"), [4000, 4000, 6000000])  # ถูกหลายรางวัลพร้อมกัน
        self.assertEqual(self.wins("2026-01-02", "123457"), [4000, 100000])
        self.assertEqual(self.wins("2026-01-02", "600099"), [2000])
        self.assertEqual(self.wins("2026-01-02", "456123"), [])  # หน้า/ท้ายสลับกันต้องไม่ถูก
        self.assertEqual(self.wins("2026-01-17", "999999"), [100000])  # ข้างเคียงของ 000000
        self.assertEqual(self.wins("2026-01-17", "000001"), [100000])

    def test_check_partial_numbers(self):
        self.assertEqual(self.wins("2026-01-02", "99"), [2000])
        self.assertEqual(self.wins("2026-01-02", "456"), [4000])
        self.assertEqual(self.wins("2026-01-02", "799"), [])  # 3 ตัวไม่เทียบกับรางวัล 2 ตัว

    def add_n3(self):
        con = lottery.sqlite3.connect(lottery.DB)
        with con:
            con.executemany("INSERT INTO result VALUES(?,?,?,?,?)", lottery.parse_n3("2026-01-02", N3, "123456", "99"))
        con.close()

    def test_n3(self):
        def wins(ticket):
            return sorted(w["key"] for w in lottery.check("2026-01-02", [ticket], "n3")[0]["wins"])
        search = lottery.search("456")
        self.add_n3()
        self.assertEqual(wins("456"), ["n3_straight3"])
        self.assertEqual(wins("456000000007"), ["n3_special", "n3_straight3"])
        self.assertEqual(wins("654000000007"), ["n3_shuffle3"])
        self.assertEqual(wins("199"), ["n3_straight2"])
        self.assertEqual(wins("991"), [])
        self.assertEqual(self.wins("2026-01-02", "456"), [4000])  # ไม่ปนกับสลาก 6 หลัก
        self.assertEqual(lottery.search("456"), search)
        self.assertEqual(len(lottery.draw("2026-01-02")), 13)

    def test_n3_rejects_mismatch(self):
        for first, last2 in (("123457", "99"), ("123456", "98")):
            with self.assertRaises(ValueError):
                lottery.parse_n3("2026-01-02", N3, first, last2)
        with self.assertRaises(ValueError):  # รางวัลพิเศษยังไม่ประกาศ ต้องดึงใหม่รอบหน้า
            lottery.parse_n3("2026-01-02", N3 | {"special": {"price": "0", "number": []}}, "123456", "99")
        triple = {k: {"price": "100.00", "number": [{"value": n}] if n else []}
                  for k, n in (("straight3", "777"), ("shuffle3", None), ("straight2", "99"), ("special", "777000000001"))}
        self.assertEqual(len(lottery.parse_n3("2026-01-02", triple, "123777", "99")), 3)  # เลขตองไม่มีสลับหลัก

    def test_sync_retries_missing_n3(self):
        dates = ["2026-01-02", "2026-02-01"]
        result = {"data": draw(), "n3": None}

        def post(path, body):
            if "Periods" in path:
                return {"result": [{"date": d} for d in dates]}
            return {"result": result}
        with patch("lottery.post", post), self.assertLogs("lottery", "WARNING"):
            self.assertEqual(lottery.sync(), 1)  # งวดใหม่เข้าได้แม้ N3 ยังไม่มา
            self.assertEqual(len(lottery.draw("2026-02-01")), 9)
            result["n3"] = N3
            self.assertEqual(lottery.sync(), 0)
        for d in dates:
            self.assertEqual(len(lottery.draw(d)), 13)

    def test_sync_rejects_draw_that_contradicts_n3(self):
        # GLO เคยส่งข้อมูลทดสอบที่รูปแบบถูกแต่ N3 ไม่ตรง ต้องไม่เก็บ และต้องรับผลจริงที่ตามมา
        result = {"data": draw("605203", "01"), "n3": N3}

        def post(path, body):
            return {"result": [{"date": "2026-02-01"}] if "Periods" in path else result}
        with patch("lottery.post", post):
            with self.assertLogs("lottery", "WARNING"):
                self.assertEqual(lottery.sync(), 0)
            self.assertEqual(lottery.draw("2026-02-01"), [])
            result["data"] = draw()
            self.assertEqual(lottery.sync(), 1)
        self.assertEqual(lottery.draw("2026-02-01")[0]["numbers"], ["123456"])

    def test_sync_replaces_draw_stored_before_n3(self):
        # ผลปลอมที่มาก่อน N3 ต้องถูกผลจริงทับ รวมถึงคำทำนายที่แคชไว้
        result = {"data": draw("605203", "01"), "n3": None}

        def post(path, body):
            return {"result": [{"date": "2026-02-01"}] if "Periods" in path else result}
        with patch("lottery.post", post), self.assertLogs("lottery", "WARNING"):
            self.assertEqual(lottery.sync(), 1)
            before = lottery.predict("last2")
            result.update(data=draw(), n3=N3)
            self.assertEqual(lottery.sync(), 0)
        self.assertEqual(lottery.draw("2026-02-01")[0]["numbers"], ["123456"])
        self.assertEqual(self.wins("2026-02-01", "605203"), [])
        self.assertNotEqual(before, lottery.predict("last2"))

    def test_sync_continues_past_failing_draw(self):
        def post(path, body):
            if "Periods" in path:
                return {"result": [{"date": "2026-02-01"}, {"date": "2026-02-16"}]}
            if body["date"] == "01":
                raise OSError("GLO ล่ม")
            return {"result": {"data": draw(), "n3": N3}}
        with patch("lottery.post", post), self.assertLogs("lottery", "WARNING"):
            lottery.sync()
        self.assertEqual(lottery.draw("2026-02-01"), [])
        self.assertEqual(len(lottery.draw("2026-02-16")), 13)

    def test_export_can_rebuild_the_database(self):
        # GitHub Actions เริ่มจากฐานข้อมูลว่างทุกครั้ง ข้อมูลต้องไม่หายแม้ GLO ล่ม
        self.add_n3()
        before = lottery.all_draws()
        with tempfile.TemporaryDirectory() as tmp, patch("lottery.SITE_DATA", Path(tmp) / "data"):
            lottery.export()
            lottery.DB = Path(tmp) / "new.db"
            with patch("lottery.post", side_effect=OSError), self.assertRaises(OSError):
                lottery.update()
            self.assertEqual(lottery.all_draws(), before)
            self.assertEqual(sorted(p.name for p in lottery.SITE_DATA.iterdir()),
                             ["draws.json", "meta.json", "predict.json", "recent.json", "stats.json"])

    def test_near1_picks_are_unique(self):
        for i in range(5):  # ดันให้ 111115 กับ 111117 ติดอันดับ ซึ่งมี 111116 ร่วมกัน
            self.add(f"2026-03-0{i + 1}", draw("111115"))
            self.add(f"2026-04-0{i + 1}", draw("111117"))
        numbers = [p["number"] for p in lottery.predict("near1")["picks"]]
        self.assertIn("111116", numbers)
        self.assertEqual((len(numbers), len(set(numbers))), (10, 10))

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
        self.assertEqual(len(web.get("/api/draw?date=2026-01-02").json()), 9)
        self.assertEqual(web.get("/api/recent").json()[0], {
            "date": "2026-01-17", "first": ["000000"], "last2": ["56"], "last3f": ["123", "777"], "last3b": ["456", "888"]})
        for bad in ("check?date=2026-01-02&ticket=12345", "check?date=2026-01-02&ticket=123456&kind=n3", "search?number=1", "stats?kind=x", "predict?prize=x", "value?tickets=0"):
            self.assertEqual(web.get("/api/" + bad).status_code, 422, bad)

    def test_check_unknown_draw_is_not_a_loss(self):
        self.assertEqual(TestClient(app).get("/api/check?date=2099-01-01&ticket=123456").status_code, 404)

    def test_assets_are_cached_but_index_is_not(self):
        web = TestClient(app)
        asset = next((STATIC / "assets").glob("*.js")).name
        self.assertIn("immutable", web.get(f"/assets/{asset}").headers["cache-control"])
        self.assertNotIn("cache-control", web.get("/assets/missing.js").headers)
        for path in ("/", "/data/meta.json"):
            self.assertEqual(web.get(path).headers["cache-control"], "no-cache")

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
