"""ดึงผลรางวัล คำนวณสถิติ แล้วเขียนไฟล์ข้อมูลของหน้าเว็บ — รัน `python lottery.py`"""
import json
import logging
import sys
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from heapq import nlargest
from itertools import permutations
from pathlib import Path

log = logging.getLogger(__name__)
SITE_DATA = Path(__file__).with_name("static") / "data"  # ไฟล์ที่หน้าเว็บอ่าน; draws.json คือข้อมูลหลัก
API = "https://www.glo.or.th/api/"
FIRST_YEAR = 2016  # API ทางการมีข้อมูลตั้งแต่งวด 2016-12-30
TICKET_PRICE = 80
MAX_AGE = 20  # วัน; งวดปกติห่างกันไม่เกิน 18 วัน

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


# ผลทุกงวดเก็บเป็น draws = {งวด: {รางวัล: [เงินรางวัล, [เลข...]]}}

# ---------- นำเข้าข้อมูล ----------

def near(number):
    return {f"{(int(number) + d) % 1_000_000:06}" for d in (-1, 1)}


def parse_draw(data):
    """แปลงผลจาก API; ValueError ถ้าไม่ครบหรือผิดรูปแบบ (API เคยส่งข้อมูลทดสอบมา)"""
    prizes = {}
    for prize, (_, count, digits, _) in PRIZES.items():
        numbers = [x["value"] for x in data[prize]["number"]]
        price = int(float(data[prize]["price"]))
        if len(numbers) != count or price <= 0:
            raise ValueError(f"{prize}: จำนวนเลขหรือเงินรางวัลผิด")
        if not all(len(n) == digits and n.isascii() and n.isdigit() for n in numbers):
            raise ValueError(f"{prize}: จำนวนหลักผิด")
        prizes[prize] = [price, numbers]
    if set(prizes["near1"][1]) != near(prizes["first"][1][0]):
        raise ValueError("near1: ไม่ตรงกับรางวัลที่ 1")
    return prizes


def parse_n3(n3, first, last2):
    """ผล N3 ผูกกับผลสลาก 6 หลักเสมอ จึงใช้ตรวจความถูกต้องได้"""
    prizes, numbers = {}, {}
    for prize in N3:
        group = n3[prize.removeprefix("n3_")]
        numbers[prize] = [x["value"] for x in group["number"]]
        price = int(float(group["price"]))
        if numbers[prize]:  # เลขตองไม่มีสามสลับหลัก
            if price <= 0:
                raise ValueError(f"{prize}: ยังไม่มีเงินรางวัล")
            prizes[prize] = [price, numbers[prize]]
    three = first[-3:]
    if (numbers["n3_straight3"] != [three] or numbers["n3_straight2"] != [last2]
            or sorted(numbers["n3_shuffle3"]) != sorted({"".join(p) for p in permutations(three)} - {three})
            or len(numbers["n3_special"]) != 1
            or not all(len(n) == 12 and n.isascii() and n.isdigit() and n.startswith(three) for n in numbers["n3_special"])):
        raise ValueError("n3: ไม่ตรงกับผลสลาก 6 หลัก")
    return prizes


def post(path, body):
    req = urllib.request.Request(API + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)["response"]


def fetch_draw(day):
    y, m, d = day.split("-")
    return post("checking/getLotteryResult", {"date": d, "month": m, "year": y})


def today():
    return datetime.now(timezone(timedelta(hours=7))).date()


def sync(draws):
    """เพิ่มงวดที่ยังไม่มีลงใน draws คืนค่างวดที่ดึงไม่ได้"""
    # ดึงทุกปีเสมอ (ราว 10 คำขอ) เพื่อเติมงวดที่เคยขาดได้เอง
    failed = []
    with ThreadPoolExecutor(4) as pool:  # 4 คำขอพร้อมกัน: เร็วขึ้นโดยไม่รบกวนเซิร์ฟเวอร์ของสำนักงานสลากฯ
        years = pool.map(lambda y: post("lottery/getPeriodsByYear", {"year": str(y), "type": "CHECKED"}),
                         range(FIRST_YEAR, today().year + 1))
        dates = sorted({p["date"] for r in years for p in (r or {}).get("result") or []} - draws.keys())
        for day, job in [(d, pool.submit(fetch_draw, d)) for d in dates]:
            try:
                response = job.result()
            except Exception as e:  # เน็ตหรือ API ล่ม: งวดเดียวที่เสียต้องไม่กันงวดอื่น
                log.error("ดึงงวด %s ไม่ได้: %r", day, e)
                failed.append(day)
                continue
            try:
                result = response["result"]
                prizes = parse_draw(result["data"])
                if day >= N3_START:
                    # รอผล N3 ให้ครบก่อนเผยแพร่ เพราะใช้ยืนยันว่าไม่ใช่ข้อมูลทดสอบของ API
                    prizes |= parse_n3(result["n3"], prizes["first"][1][0], prizes["last2"][1][0])
            except (ValueError, KeyError, TypeError) as e:
                log.warning("ข้ามงวด %s: %r", day, e)
                continue
            draws[day] = prizes
    return failed


# ---------- คำนวณ ----------

def recent(draws, limit=12):
    """ผลย่อของงวดล่าสุด ใหม่ไปเก่า"""
    return [{"date": d} | {p: draws[d][p][1] for p in ("first", "last2", "last3f", "last3b")}
            for d in sorted(draws, reverse=True)[:limit]]


def stats(draws, kind):
    _, prize, digits = STATS[kind]
    dates = sorted(draws, reverse=True)
    ago = {d: i for i, d in enumerate(dates)}
    count, last = Counter(), {}
    for day in reversed(dates):
        for n in draws[day][prize][1]:
            count[n[-digits:]] += 1
            last[n[-digits:]] = day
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


def predict(draws, prize, k=10):
    _, count, digits, _ = PRIZES[prize]
    chance = count / 10 ** digits
    if prize == "near1":  # เลขข้างเคียงถูกกำหนดโดยรางวัลที่ 1 เสมอ
        scores = {}
        for p in predict(draws, "first", k)["picks"]:
            for n in sorted(near(p["number"])):
                scores.setdefault(n, p["score"])  # เลขห่างกัน 2 มีเลขข้างเคียงร่วมกัน
        return {"chance": chance, "picks": [{"number": n, "score": s} for n, s in list(scores.items())[:k]], "backtest": None}

    weights = [[1] * 10 for _ in range(digits)]  # เริ่มที่ 1 เพื่อไม่ให้เลขใดมีโอกาสเป็นศูนย์
    hits = tested = 0
    for i, day in enumerate(sorted(draws)):
        numbers = draws[day][prize][1]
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

def export(draws):
    """เขียนข้อมูลทั้งหมดเป็น JSON เว็บจึงขึ้นโฮสต์ที่เสิร์ฟได้แค่ไฟล์ได้"""
    SITE_DATA.mkdir(parents=True, exist_ok=True)
    for name, data in {
        "meta": {"dates": sorted(draws, reverse=True), "names": NAMES, "prizes": PRIZES, "ticketPrice": TICKET_PRICE,
                 "stats": {k: v[0] for k, v in STATS.items()}},
        "recent": {"draws": recent(draws)},
        "draws": {d: dict(sorted(draws[d].items())) for d in sorted(draws, reverse=True)},
        "stats": {k: stats(draws, k) for k in STATS},
        "predict": {k: predict(draws, k) for k in PRIZES},
    }.items():
        # หนึ่งคีย์ต่อบรรทัด ให้ git เก็บเฉพาะงวดที่เพิ่ม
        lines = (json.dumps(k) + ":" + json.dumps(v, ensure_ascii=False, separators=(",", ":")) for k, v in data.items())
        tmp = SITE_DATA / f"{name}.tmp"
        tmp.write_bytes(("{\n" + ",\n".join(lines) + "\n}\n").encode())
        tmp.replace(SITE_DATA / f"{name}.json")  # สลับทีเดียว คนที่เปิดเว็บอยู่ไม่เจอไฟล์ครึ่งเดียว


def update():
    """ดึงงวดใหม่แล้วเขียนไฟล์ของหน้าเว็บ คืนค่า False ถ้าต้องมีคนมาดู"""
    saved = SITE_DATA / "draws.json"
    draws = json.loads(saved.read_bytes()) if saved.exists() else {}
    before = len(draws)
    failed = sync(draws)
    export(draws)
    log.info("เพิ่ม %s งวด รวม %s งวด", len(draws) - before, len(draws))
    # จับกรณีที่ดึงได้แต่ไม่มีงวดใหม่เลย เช่น API เปลี่ยนรูปแบบ
    stale = not draws or (today() - date.fromisoformat(max(draws))).days > MAX_AGE
    if stale:
        log.error("งวดล่าสุดเก่ากว่า %s วัน ตรวจว่า API เปลี่ยนไปหรือไม่", MAX_AGE)
    return not failed and not stale


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.exit(0 if update() else 1)  # ให้ GitHub Actions แจ้งเมื่อมีปัญหา
