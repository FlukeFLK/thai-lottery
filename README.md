# เลขทอง

เว็บตรวจและวิเคราะห์สลากกินแบ่งรัฐบาลไทย มีผลรางวัลย้อนหลังตั้งแต่งวด 30 ธันวาคม 2559 และดึงงวดใหม่ให้เอง

![หน้าแรกของเว็บ แสดงผลงวดล่าสุดและงวดย้อนหลัง](docs/screenshot.png)

## ทำอะไรได้บ้าง

- **ตรวจรางวัล** ครั้งละหลายใบ ทั้งสลาก 6 หลัก เลข 2–3 ตัว และสลาก N3 (ตั้งแต่งวด 1 พฤศจิกายน 2567)
- **ทำนายงวดหน้า** 10 เลขต่อรางวัลจากความถี่ในอดีต พร้อมผลทดสอบย้อนหลังเทียบกับการสุ่ม
- **สถิติ** เลขที่ออกบ่อยและเลขที่ไม่ออกนาน
- **ค้นเลข** ว่าเคยออกงวดไหน รางวัลอะไร
- **ความคุ้มค่า** โอกาสถูกและเงินที่ได้คืนเฉลี่ยตามจำนวนใบที่ซื้อ

> **หวยออกแบบสุ่ม** ทุกเลขมีโอกาสเท่ากันทุกงวด การทำนายในเว็บนี้ไม่ได้เพิ่มโอกาสถูกรางวัล และไม่ควรใช้ตัดสินใจลงเงิน

## เริ่มใช้งาน

ต้องมี [Python](https://www.python.org/downloads/) 3.12 ขึ้นไป ไม่ต้องติดตั้ง Node

```bash
git clone https://github.com/FlukeFLK/LekTong-ThaiLottery.git
cd LekTong-ThaiLottery
python -m pip install -r requirements.txt
python lottery.py
python -m uvicorn app:app
```

แล้วเปิด http://127.0.0.1:8000

`python lottery.py` สร้าง `lottery.db` จากข้อมูลใน `static/data/` ดึงงวดที่ยังขาด แล้วเขียนไฟล์ข้อมูลของหน้าเว็บใหม่ รันซ้ำได้เมื่ออยากอัปเดตทันที

## นำขึ้น Cloudflare

หน้าเว็บอ่านข้อมูลจากไฟล์ใน `static/` อย่างเดียว จึงเผยแพร่เป็น static assets บน Cloudflare Workers ได้โดยไม่ต้องมีเซิร์ฟเวอร์ Python ค่าอยู่ใน `wrangler.jsonc` เมื่อเชื่อม repository กับ Workers Builds ให้ตั้ง root directory เป็น `/` เว้น build command ว่าง และใช้ deploy command `npx wrangler deploy`

GitHub Actions (`.github/workflows/update.yml`) ดึงผลงวดใหม่ทุกวันช่วง 16:30–20:30 น. และ commit เมื่อข้อมูลเปลี่ยน แล้ว Cloudflare จะเผยแพร่ให้เอง

## ข้อมูลมาจากไหน

ผลรางวัลมาจาก API ของ[สำนักงานสลากกินแบ่งรัฐบาล](https://www.glo.or.th) เก็บไว้ในฐานข้อมูล SQLite ในเครื่อง ระหว่างที่เว็บเปิดอยู่จะเช็กงวดใหม่ทุก 1 ชั่วโมง งวดที่ข้อมูลไม่ครบหรือผิดรูปแบบจะไม่ถูกบันทึก และจะลองใหม่รอบถัดไป

โปรเจกต์นี้ไม่ใช่เว็บทางการและไม่เกี่ยวข้องกับสำนักงานสลากฯ โปรดตรวจผลกับสำนักงานสลากฯ อีกครั้งก่อนขึ้นเงิน

## โครงสร้างโค้ด

| ไฟล์ | หน้าที่ |
|---|---|
| `lottery.py` | ดึงข้อมูล ฐานข้อมูล และการคำนวณทั้งหมด |
| `app.py` | API และเซิร์ฟเวอร์เว็บ (FastAPI) |
| `frontend/` | หน้าเว็บ (React, Vite, Tailwind CSS) |
| `static/` | หน้าเว็บที่ build แล้ว และข้อมูลจาก `lottery.py` ใน `static/data/` ห้ามแก้โดยตรง |
| `wrangler.jsonc` | ค่าสำหรับนำขึ้น Cloudflare |
| `test_lottery.py` | เทสต์ฝั่งเซิร์ฟเวอร์ (เทสต์หน้าเว็บอยู่ใน `frontend/src/`) |
| `render.yaml` | ค่าสำหรับนำขึ้น Render (ยังไม่เคยลองกับโฮสต์จริง) |

เมื่อเปิดเว็บแล้ว ดูรายการ API ได้ที่ http://127.0.0.1:8000/docs

## แก้โค้ด

รันเทสต์ (บรรทัดที่สองต้องมี Node.js และรัน `npm install` ใน `frontend` ก่อน):

```bash
python -m unittest
npm --prefix frontend test
```

แก้หน้าเว็บต้องมี [Node.js](https://nodejs.org) 22 ขึ้นไป เปิดเซิร์ฟเวอร์ Python ไว้ แล้วเปิดอีกหน้าต่างหนึ่ง:

```bash
cd frontend
npm install
npm run dev
```

เมื่อแก้เสร็จให้รัน `npm run build` ก่อน commit เพื่ออัปเดตไฟล์ใน `static/`

## License

โค้ดใช้สัญญาอนุญาต [MIT](LICENSE) ส่วนฟอนต์ Prompt ใน `static/assets/` ใช้ [SIL Open Font License](https://openfontlicense.org)
