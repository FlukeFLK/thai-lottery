import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { proxy: { '/data': 'http://127.0.0.1:8000' } },
  // build ลงโฟลเดอร์ที่เผยแพร่ ไม่ล้างทั้งโฟลเดอร์เพราะ static/data มาจาก lottery.py (npm run build ล้างแค่ assets)
  build: { outDir: '../static', emptyOutDir: false },
})
