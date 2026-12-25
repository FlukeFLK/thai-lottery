"""เว็บ — รัน `python -m uvicorn app:app` แล้วเปิด http://127.0.0.1:8000"""
import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse

import lottery

log = logging.getLogger("uvicorn.error")


async def sync_forever():
    while True:
        try:
            log.info("sync: เพิ่ม %s งวด", await asyncio.to_thread(lottery.sync))
        except Exception:  # เน็ตหรือ API ล่มต้องไม่ทำให้เว็บล่ม รอบหน้าลองใหม่
            log.exception("sync ล้มเหลว")
        await asyncio.sleep(3600)


@asynccontextmanager
async def lifespan(_):
    lottery.init_db()
    task = asyncio.create_task(sync_forever())
    yield
    task.cancel()


app = FastAPI(title="ThaiLottery", lifespan=lifespan)
Ticket = Annotated[str, Query(pattern="^[0-9]{6}$")]
Prize = Literal[tuple(lottery.PRIZES)]
Kind = Literal[tuple(lottery.STATS)]


@app.get("/")
def index():
    return FileResponse(Path(__file__).with_name("static") / "index.html")


@app.get("/api/meta")
def meta():
    return {"dates": lottery.draw_dates(),
            "prizes": {k: v[0] for k, v in lottery.PRIZES.items()},
            "stats": {k: v[0] for k, v in lottery.STATS.items()}}


@app.get("/api/check")
def check(date: Annotated[str, Query(pattern=r"^\d{4}-\d\d-\d\d$")], ticket: Annotated[list[Ticket], Query(max_length=100)]):
    return [{"ticket": t, "wins": lottery.check(date, t)} for t in ticket]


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
