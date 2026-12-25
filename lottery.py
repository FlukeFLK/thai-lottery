"""ฐานข้อมูลและการคำนวณทั้งหมด (ไม่ผูกกับเว็บ) — รัน `python lottery.py` เพื่อดึงงวดใหม่"""
import json
import sqlite3
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from heapq import nlargest
from pathlib import Path

DB = Path(__file__).with_name("lottery.db")
API = "https://www.glo.or.th/api/"
FIRST_YEAR = 2016  # API ทางการมีข้อมูลตั้งแต่งวด 2016-12-30
TICKET_PRICE = 80

# รางวัล: (ชื่อ, จำนวนเลขที่ออกต่องวด, จำนวนหลัก, เงินรางวัลต่อใบ)
PRIZES = {
    "first": ("รางวัลที่ 1", 1, 6, 6_000_000),
    "near1": ("ข้างเคียงรางวัลที่ 1", 2, 6, 100_000),
    "second": ("รางวัลที่ 2", 5, 6, 200_000),
    "third": ("รางวัลที่ 3", 10, 6, 80_000),
    "fourth": ("รางวัลที่ 4", 50, 6, 40_000),
    "fifth": ("รางวัลที่ 5", 100, 6, 20_000),
    "last3f": ("เลขหน้า 3 ตัว", 2, 3, 4_000),
    "last3b": ("เลขท้าย 3 ตัว", 2, 3, 4_000),
    "last2": ("เลขท้าย 2 ตัว", 1, 2, 2_000),
}

# มุมมองสถิติ: (ชื่อ, รางวัล, ใช้กี่หลักท้าย)
STATS = {
    "last2": ("เลขท้าย 2 ตัว (ล่าง)", "last2", 2),
    "top2": ("2 ตัวท้ายรางวัลที่ 1 (บน)", "first", 2),
    "top3": ("3 ตัวท้ายรางวัลที่ 1 (บน)", "first", 3),
    "last3f": ("เลขหน้า 3 ตัว", "last3f", 3),
    "last3b": ("เลขท้าย 3 ตัว", "last3b", 3),
}


def query(sql, args=()):
    with closing(sqlite3.connect(DB)) as con:
        return con.execute(sql, args).fetchall()


# ---------- นำเข้าข้อมูล ----------

def init_db():
    with closing(sqlite3.connect(DB)) as con, con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("""CREATE TABLE IF NOT EXISTS result(
            date TEXT, prize TEXT, seq INTEGER, number TEXT NOT NULL, price INTEGER NOT NULL,
            PRIMARY KEY(date, prize, seq)) WITHOUT ROWID""")
        con.execute("CREATE INDEX IF NOT EXISTS result_number ON result(number)")
        con.execute("CREATE INDEX IF NOT EXISTS result_prize ON result(prize, date)")


def near(number):
    return {f"{(int(number) + d) % 1_000_000:06}" for d in (-1, 1)}


def parse_draw(date, data):
    """แปลงผลจาก API เป็นแถวข้อมูล; ValueError ถ้าไม่ครบหรือผิดรูปแบบ (API เคยส่งข้อมูลทดสอบมา)"""
    rows = []
    for prize, (_, count, digits, _) in PRIZES.items():
        numbers = [x["value"] for x in data[prize]["number"]]
        price = int(float(data[prize]["price"]))
        if len(numbers) != count or price <= 0:
            raise ValueError(f"{prize}: จำนวนเลขหรือเงินรางวัลผิด")
        if not all(len(n) == digits and n.isascii() and n.isdigit() for n in numbers):
            raise ValueError(f"{prize}: จำนวนหลักผิด")
        rows += [(date, prize, i, n, price) for i, n in enumerate(numbers)]
    if {r[3] for r in rows if r[1] == "near1"} != near(data["first"]["number"][0]["value"]):
        raise ValueError("near1: ไม่ตรงกับรางวัลที่ 1")
    return rows


def post(path, body):
    req = urllib.request.Request(API + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)["response"]


def fetch_draw(date):
    y, m, d = date.split("-")
    return post("checking/getLotteryResult", {"date": d, "month": m, "year": y})


def sync():
    """ดึงเฉพาะงวดที่ยังไม่มี คืนค่าจำนวนงวดที่เพิ่ม"""
    init_db()
    have = {d for d, in query("SELECT DISTINCT date FROM result")}
    # ดึงทุกปีเสมอ (ราว 10 คำขอ) เพื่อเติมงวดที่เคยขาดได้เอง
    this_year = datetime.now(timezone(timedelta(hours=7))).year
    added = 0
    with ThreadPoolExecutor(4) as pool:  # 4 คำขอพร้อมกัน: เร็วขึ้นโดยไม่รบกวนเซิร์ฟเวอร์ของสำนักงานสลากฯ
        years = pool.map(lambda y: post("lottery/getPeriodsByYear", {"year": str(y), "type": "CHECKED"}),
                         range(FIRST_YEAR, this_year + 1))
        dates = sorted({p["date"] for r in years for p in (r or {}).get("result") or []} - have)
        for date, res in zip(dates, pool.map(fetch_draw, dates)):
            try:
                rows = parse_draw(date, res["result"]["data"])
            except (ValueError, KeyError, TypeError) as e:
                print(f"ข้ามงวด {date}: {e!r}")
                continue
            with closing(sqlite3.connect(DB)) as con, con:
                con.executemany("INSERT OR IGNORE INTO result VALUES(?,?,?,?,?)", rows)
            added += 1
    return added


# ---------- คำนวณ ----------

def draw_dates():
    return [d for d, in query("SELECT DISTINCT date FROM result ORDER BY date DESC")]


def check(date, ticket):
    rows = query(
        """SELECT prize, number, price FROM result WHERE date = ?1 AND number = CASE prize
           WHEN 'last3f' THEN substr(?2, 1, 3) WHEN 'last3b' THEN substr(?2, -3)
           WHEN 'last2' THEN substr(?2, -2) ELSE ?2 END""", (date, ticket))
    return [{"prize": PRIZES[p][0], "number": n, "price": price} for p, n, price in rows]


def search(number):
    """เลขที่ตรงทั้งตัว หรือเป็นเลขลงท้ายของรางวัลที่ 1"""
    rows = query("""SELECT date, prize, number FROM result
                    WHERE number = ?1 OR (prize = 'first' AND substr(number, -length(?1)) = ?1)
                    ORDER BY date DESC""", (number,))
    return [{"date": d, "prize": PRIZES[p][0], "number": n} for d, p, n in rows]


def stats(kind):
    _, prize, digits = STATS[kind]
    dates = draw_dates()
    ago = {d: i for i, d in enumerate(dates)}
    count, last = Counter(), {}
    for date, n in query("SELECT date, substr(number, ?) FROM result WHERE prize = ? ORDER BY date", (-digits, prize)):
        count[n] += 1
        last[n] = date
    numbers = [{"number": n, "count": count[n], "last": last.get(n), "ago": ago.get(last.get(n))}
               for n in (f"{i:0{digits}}" for i in range(10 ** digits))]
    return {"draws": len(dates), "expected": len(dates) * PRIZES[prize][1] / 10 ** digits, "numbers": numbers}


def top_numbers(weights, k):
    """k เลขที่คะแนนสูงสุด โดยคะแนน = ผลคูณความถี่ของเลขในแต่ละหลัก"""
    best = [("", 1.0)]
    for w in weights:
        total = sum(w)
        best = nlargest(k, ((n + str(d), p * c / total) for n, p in best for d, c in enumerate(w)), key=lambda x: x[1])
    return best


def predict(prize, k=10):
    return _predict(prize, k, query("SELECT max(date) FROM result")[0][0])


@lru_cache(maxsize=64)
def _predict(prize, k, _latest):  # _latest ทำให้แคชหมดอายุเมื่อมีงวดใหม่
    _, count, digits, _ = PRIZES[prize]
    chance = count / 10 ** digits
    if prize == "near1":  # เลขข้างเคียงถูกกำหนดโดยรางวัลที่ 1 เสมอ
        picks = [{"number": n, "score": p["score"]}
                 for p in _predict("first", k // 2, _latest)["picks"] for n in sorted(near(p["number"]))]
        return {"chance": chance, "picks": picks, "backtest": None}

    draws = {}
    for date, n in query("SELECT date, number FROM result WHERE prize = ? ORDER BY date", (prize,)):
        draws.setdefault(date, []).append(n)
    weights = [[1] * 10 for _ in range(digits)]  # เริ่มที่ 1 เพื่อไม่ให้เลขใดมีโอกาสเป็นศูนย์
    hits = tested = 0
    for i, numbers in enumerate(draws.values()):
        if i >= 48:  # ทดสอบย้อนหลัง: ทายแต่ละงวดด้วยข้อมูลก่อนหน้านั้นเท่านั้น หลังมีข้อมูลราว 2 ปี
            guess = {n for n, _ in top_numbers(weights, k)}
            hits += sum(n in guess for n in numbers)
            tested += 1
        for n in numbers:
            for pos, digit in enumerate(n):
                weights[pos][int(digit)] += 1
    return {
        "chance": chance,
        # คะแนน = โมเดลให้โอกาสกี่เท่าของการสุ่มล้วน
        "picks": [{"number": n, "score": p * 10 ** digits} for n, p in top_numbers(weights, k)],
        "backtest": {"draws": tested, "hits": hits, "expected": tested * k * chance},
    }


def value(tickets):
    """ค่าเฉลี่ยทางทฤษฎีเมื่อซื้อเลขสุ่ม `tickets` ใบ"""
    lose, back, prizes = 1.0, 0.0, []
    for name, count, digits, price in PRIZES.values():
        chance = count / 10 ** digits
        lose *= 1 - chance
        back += chance * price
        prizes.append({"prize": name, "price": price, "one_in": round(1 / chance), "any": 1 - (1 - chance) ** tickets})
    cost = tickets * TICKET_PRICE
    return {"cost": cost, "back": back * tickets, "net": back * tickets - cost,
            "win_any": 1 - lose ** tickets, "prizes": prizes}


if __name__ == "__main__":
    print(f"เพิ่ม {sync()} งวด รวม {len(draw_dates())} งวด")
