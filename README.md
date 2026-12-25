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

ใช้งานได้ที่ https://lektong-thailottery.phacharapon-work.workers.dev

ถ้าจะเปิดในเครื่อง ต้องมี [Python](https://www.python.org/downloads/) 3.12 ขึ้นไป ไม่ต้องติดตั้งไลบรารีหรือ Node

```bash
git clone https://github.com/FlukeFLK/LekTong-ThaiLottery.git
cd LekTong-ThaiLottery
python -m http.server 8000 --bind 127.0.0.1 -d static
```

แล้วเปิด http://127.0.0.1:8000

ผลรางวัลมากับ repository แล้ว เมื่อมีงวดใหม่ให้รัน `git restore static/data` แล้ว `git pull` หรือดึงจากสำนักงานสลากฯ เองด้วย `python lottery.py`

## นำขึ้น Cloudflare

หน้าเว็บอ่านข้อมูลจากไฟล์ใน `static/` อย่างเดียว จึงเผยแพร่เป็น static assets บน Cloudflare Workers ได้ ค่าอยู่ใน `wrangler.jsonc` เมื่อเชื่อม repository กับ Workers Builds ให้ตั้ง root directory เป็น `/` เว้น build command ว่าง และใช้ deploy command `npx wrangler deploy`

GitHub Actions (`.github/workflows/update.yml`) ดึงผลงวดใหม่ทุกวันช่วง 16:30–20:30 น. และ commit เมื่อข้อมูลเปลี่ยน แล้ว Cloudflare จะเผยแพร่ให้เอง ถ้าดึงงวดไหนไม่ได้ งานจะขึ้นว่าล้มเหลว

## ข้อมูลมาจากไหน

ผลรางวัลมาจาก API ของ[สำนักงานสลากกินแบ่งรัฐบาล](https://www.glo.or.th) งวดที่ข้อมูลไม่ครบหรือผิดรูปแบบจะไม่ถูกบันทึก และจะลองใหม่รอบถัดไป ตั้งแต่งวด 1 พฤศจิกายน 2567 ต้องมีผล N3 ครบและตรงกับสลาก 6 หลักก่อนจึงจะแสดง ผลบนเว็บจึงอาจขึ้นช้ากว่าเว็บทางการ

โปรเจกต์นี้ไม่ใช่เว็บทางการและไม่เกี่ยวข้องกับสำนักงานสลากฯ โปรดตรวจผลกับสำนักงานสลากฯ อีกครั้งก่อนขึ้นเงิน

## โครงสร้างโค้ด

| ไฟล์ | หน้าที่ |
|---|---|
| `lottery.py` | ดึงข้อมูล คำนวณสถิติและคำทำนาย แล้วเขียน `static/data/` |
| `frontend/` | หน้าเว็บ (React, Vite, Tailwind CSS) กติกาตรวจรางวัลอยู่ใน `src/lottery.js` |
| `static/` | หน้าเว็บที่ build แล้ว และข้อมูลจาก `lottery.py` ใน `static/data/` ห้ามแก้โดยตรง |
| `wrangler.jsonc` | ค่าสำหรับนำขึ้น Cloudflare |
| `test_lottery.py` | เทสต์ของ `lottery.py` (เทสต์หน้าเว็บอยู่ใน `frontend/src/`) |

## แก้โค้ด

รันเทสต์ (บรรทัดที่สองต้องมี Node.js และรัน `npm install` ใน `frontend` ก่อน):

```bash
python -m unittest
npm --prefix frontend test
```

แก้หน้าเว็บต้องมี [Node.js](https://nodejs.org) 22 ขึ้นไป เปิดเว็บในเครื่องตามด้านบนไว้ แล้วเปิดอีกหน้าต่างหนึ่ง:

```bash
cd frontend
npm install
npm run dev
```

เมื่อแก้เสร็จให้รัน `npm run build` ก่อน commit เพื่ออัปเดตไฟล์ใน `static/`

## License

โค้ดใช้สัญญาอนุญาต [MIT](LICENSE) ส่วนฟอนต์ Prompt ใน `static/assets/` ใช้ [SIL Open Font License](https://openfontlicense.org)
