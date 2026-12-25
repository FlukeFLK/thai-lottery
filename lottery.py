"""ดึงผลรางวัล คำนวณสถิติ แล้วเขียนไฟล์ข้อมูลของหน้าเว็บ — รัน `python lottery.py`"""
import json
import logging
import sqlite3
import sys
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
from heapq import nlargest
from itertools import permutations
from pathlib import Path

log = logging.getLogger(__name__)
DB = Path(__file__).with_name("lottery.db")
SITE_DATA = Path(__file__).with_name("static") / "data"  # ไฟล์ที่หน้าเว็บอ่าน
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

# สลาก N3: เงินรางวัลเปลี่ยนทุกงวดตามยอดขาย จึงไม่มีค่าคงที่ให้คำนวณความคุ้มค่า
N3_START = "2024-11-01"
N3 = {"n3_straight3": "N3 สามตรง", "n3_shuffle3": "N3 สามสลับหลัก", "n3_straight2": "N3 สองตรง", "n3_special": "N3 รางวัลพิเศษ"}
NAMES = {k: v[0] for k, v in PRIZES.items()} | N3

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


def parse_n3(date, n3, first, last2):
    """ผล N3 ผูกกับผลสลาก 6 หลักเสมอ จึงใช้ตรวจความถูกต้องได้"""
    rows, numbers = [], {}
    for prize in N3:
        group = n3[prize.removeprefix("n3_")]
        numbers[prize] = [x["value"] for x in group["number"]]
        price = int(float(group["price"]))
        if numbers[prize] and price <= 0:
            raise ValueError(f"{prize}: ยังไม่มีเงินรางวัล")
        rows += [(date, prize, i, n, price) for i, n in enumerate(numbers[prize])]
    three = first[-3:]
    if (numbers["n3_straight3"] != [three] or numbers["n3_straight2"] != [last2]
            or sorted(numbers["n3_shuffle3"]) != sorted({"".join(p) for p in permutations(three)} - {three})
            or len(numbers["n3_special"]) != 1
            or not all(len(n) == 12 and n.isascii() and n.isdigit() and n.startswith(three) for n in numbers["n3_special"])):
        raise ValueError("n3: ไม่ตรงกับผลสลาก 6 หลัก")
    return rows


def post(path, body):
    req = urllib.request.Request(API + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)["response"]


def fetch_draw(date):
    y, m, d = date.split("-")
    return post("checking/getLotteryResult", {"date": d, "month": m, "year": y})


def sync():
    """ดึงเฉพาะงวดที่ยังไม่มี คืนค่า (จำนวนงวดที่เพิ่ม, งวดที่ดึงไม่ได้)"""
    have = set(draw_dates())
    # ดึงทุกปีเสมอ (ราว 10 คำขอ) เพื่อเติมงวดที่เคยขาดได้เอง
    this_year = datetime.now(timezone(timedelta(hours=7))).year
    added, failed = 0, []
    with ThreadPoolExecutor(4) as pool:  # 4 คำขอพร้อมกัน: เร็วขึ้นโดยไม่รบกวนเซิร์ฟเวอร์ของสำนักงานสลากฯ
        years = pool.map(lambda y: post("lottery/getPeriodsByYear", {"year": str(y), "type": "CHECKED"}),
                         range(FIRST_YEAR, this_year + 1))
        dates = sorted({p["date"] for r in years for p in (r or {}).get("result") or []} - have)
        for date, job in [(d, pool.submit(fetch_draw, d)) for d in dates]:
            try:
                response = job.result()
            except Exception as e:  # เน็ตหรือ API ล่ม: งวดเดียวที่เสียต้องไม่กันงวดอื่น
                log.error("ดึงงวด %s ไม่ได้: %r", date, e)
                failed.append(date)
                continue
            try:
                result = response["result"]
                rows = parse_draw(date, result["data"])
                if date >= N3_START:
                    # รอผล N3 ให้ครบก่อนเผยแพร่ เพราะใช้ยืนยันว่าไม่ใช่ข้อมูลทดสอบของ API
                    number = {p: n for _, p, _, n, _ in rows}
                    rows += parse_n3(date, result["n3"], number["first"], number["last2"])
            except (ValueError, KeyError, TypeError) as e:
                log.warning("ข้ามงวด %s: %r", date, e)
                continue
            with closing(sqlite3.connect(DB)) as con, con:
                con.executemany("INSERT INTO result VALUES(?,?,?,?,?)", rows)
            added += 1
    return added, failed


# ---------- คำนวณ ----------

def draw_dates():
    return [d for d, in query("SELECT DISTINCT date FROM result ORDER BY date DESC")]


def recent(limit=12):
    """ผลย่อของงวดล่าสุด ใหม่ไปเก่า"""
    draws = {}
    for date, prize, number in query(
            """SELECT date, prize, number FROM result WHERE prize IN ('first', 'last2', 'last3f', 'last3b')
               AND date IN (SELECT DISTINCT date FROM result ORDER BY date DESC LIMIT ?) ORDER BY date DESC, seq""", (limit,)):
        draws.setdefault(date, {"date": date}).setdefault(prize, []).append(number)
    return list(draws.values())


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
    _, count, digits, _ = PRIZES[prize]
    chance = count / 10 ** digits
    if prize == "near1":  # เลขข้างเคียงถูกกำหนดโดยรางวัลที่ 1 เสมอ
        scores = {}
        for p in predict("first", k)["picks"]:
            for n in sorted(near(p["number"])):
                scores.setdefault(n, p["score"])  # เลขห่างกัน 2 มีเลขข้างเคียงร่วมกัน
        return {"chance": chance, "picks": [{"number": n, "score": s} for n, s in list(scores.items())[:k]], "backtest": None}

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


# ---------- ไฟล์ข้อมูลของหน้าเว็บ ----------

def all_draws():
    """{งวด: {รางวัล: [เงินรางวัล, [เลข...]]}} ใหม่ไปเก่า"""
    draws = {}
    for date, prize, number, price in query("SELECT date, prize, number, price FROM result ORDER BY date DESC, prize, seq"):
        draws.setdefault(date, {}).setdefault(prize, [price, []])[1].append(number)
    return draws


def export():
    """เขียนข้อมูลทั้งหมดเป็น JSON เว็บจึงขึ้นโฮสต์ที่เสิร์ฟได้แค่ไฟล์ได้"""
    SITE_DATA.mkdir(parents=True, exist_ok=True)
    for name, data in {
        "meta": {"dates": draw_dates(), "names": NAMES, "prizes": PRIZES, "ticketPrice": TICKET_PRICE,
                 "stats": {k: v[0] for k, v in STATS.items()}},
        "recent": {"draws": recent()},
        "draws": all_draws(),
        "stats": {k: stats(k) for k in STATS},
        "predict": {k: predict(k) for k in PRIZES},
    }.items():
        # หนึ่งคีย์ต่อบรรทัด ให้ git เก็บเฉพาะงวดที่เพิ่ม
        lines = (json.dumps(k) + ":" + json.dumps(v, ensure_ascii=False, separators=(",", ":")) for k, v in data.items())
        tmp = SITE_DATA / f"{name}.tmp"
        tmp.write_bytes(("{\n" + ",\n".join(lines) + "\n}\n").encode())
        tmp.replace(SITE_DATA / f"{name}.json")  # สลับทีเดียว คนที่เปิดเว็บอยู่ไม่เจอไฟล์ครึ่งเดียว


def restore():
    """ฐานข้อมูลว่าง (เพิ่ง clone หรือรันบน GitHub Actions): เริ่มจาก draws.json ไม่ต้องดึงทุกงวดใหม่"""
    saved = SITE_DATA / "draws.json"
    if draw_dates() or not saved.exists():
        return
    rows = [(date, prize, i, n, price) for date, prizes in json.loads(saved.read_bytes()).items()
            for prize, (price, numbers) in prizes.items() for i, n in enumerate(numbers)]
    with closing(sqlite3.connect(DB)) as con, con:
        con.executemany("INSERT INTO result VALUES(?,?,?,?,?)", rows)


def update():
    """ดึงงวดใหม่แล้วเขียนไฟล์ของหน้าเว็บ คืนค่างวดที่ดึงไม่ได้"""
    init_db()
    restore()
    added, failed = sync()
    export()
    log.info("เพิ่ม %s งวด รวม %s งวด", added, len(draw_dates()))
    return failed


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.exit(1 if update() else 0)  # ให้ GitHub Actions แจ้งเมื่อมีงวดที่ดึงไม่ได้
