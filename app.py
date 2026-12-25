"""เว็บ — รัน `python -m uvicorn app:app` แล้วเปิด http://127.0.0.1:8000"""
import asyncio
import logging
import time
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import lottery

STATIC = Path(__file__).with_name("static")  # สร้างจาก frontend/ ด้วย npm run build
log = logging.getLogger("uvicorn.error")


async def sync_forever():
    while True:
        try:
            log.info("sync: เพิ่ม %s งวด", await asyncio.to_thread(lottery.update))
        except Exception:  # เน็ตหรือ API ล่มต้องไม่ทำให้เว็บล่ม รอบหน้าลองใหม่
            log.exception("sync ล้มเหลว")
        await asyncio.sleep(3600)


@asynccontextmanager
async def lifespan(_):
    lottery.init_db()
    task = asyncio.create_task(sync_forever())
    yield
    task.cancel()


class Files(StaticFiles):
    def __init__(self, folder, cache):
        super().__init__(directory=STATIC / folder, check_dir=False)
        self.cache = cache

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = self.cache
        return response


app = FastAPI(title="ThaiLottery", lifespan=lifespan)
app.add_middleware(GZipMiddleware)
# ชื่อไฟล์ใน assets มีแฮชของเนื้อหา เบราว์เซอร์จึงเก็บไว้ได้ตลอด ส่วน data เปลี่ยนเมื่อมีงวดใหม่
app.mount("/assets", Files("assets", "public, max-age=31536000, immutable"))
app.mount("/data", Files("data", "no-cache"))

RATE_LIMIT = 120  # คำขอ API ต่อนาทีต่อ IP
hits = Counter()


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    # shortcut: นับในหน่วยความจำและเชื่อ X-Forwarded-For ซึ่งปลอมได้, ใช้ตัวกรองหน้าเว็บ (เช่น Cloudflare) เมื่อถูกโจมตีจริงหรือรันหลายโปรเซส
    if request.url.path.startswith("/api/"):
        minute = int(time.time() // 60)
        if hits["minute"] != minute:
            hits.clear()
            hits["minute"] = minute
        key = ("ip", request.client.host)
        hits[key] += 1
        if hits[key] > RATE_LIMIT:
            return JSONResponse({"detail": "เรียกถี่เกินไป รอ 1 นาทีแล้วลองใหม่"}, 429, {"Retry-After": "60"})
    return await call_next(request)


Ticket = Annotated[str, Query(pattern="^[0-9]{2,12}$")]
Date = Annotated[str, Query(pattern=r"^\d{4}-\d\d-\d\d$")]
Prize = Literal[tuple(lottery.PRIZES)]
Kind = Literal[tuple(lottery.STATS)]


@app.get("/")
def index():
    # no-cache: ให้เบราว์เซอร์ถามก่อนใช้ของเก่า เพราะชื่อไฟล์ใน assets เปลี่ยนทุกครั้งที่ build
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/api/meta")
def meta():
    return {"dates": lottery.draw_dates(),
            "prizes": {k: v[0] for k, v in lottery.PRIZES.items()},
            "stats": {k: v[0] for k, v in lottery.STATS.items()}}


@app.get("/api/recent")
def recent():
    return lottery.recent()


@app.get("/api/draw")
def draw(date: Date):
    return lottery.draw(date)


@app.get("/api/check")
def check(date: Date, ticket: Annotated[list[Ticket], Query(max_length=100)],
          kind: Literal[tuple(lottery.TICKET_DIGITS)] = "l6"):
    if any(len(t) not in lottery.TICKET_DIGITS[kind] for t in ticket):
        raise HTTPException(422, "จำนวนหลักไม่ถูกต้อง")
    if not lottery.draw(date):  # ไม่มีข้อมูลงวดนี้ ต่างจากไม่ถูกรางวัล
        raise HTTPException(404, "ไม่มีผลของงวดนี้")
    return lottery.check(date, ticket, kind)


@app.get("/api/search")
def search(number: Annotated[str, Query(pattern="^[0-9]{2,6}$")]):
    return lottery.search(number)


@app.get("/api/stats")
def stats(kind: Kind):
    return lottery.stats(kind)


@app.get("/api/predict")
def predict(prize: Prize):
    return lottery.predict(prize)


@app.get("/api/value")
def value(tickets: Annotated[int, Query(ge=1, le=10_000)]):
    return lottery.value(tickets)
