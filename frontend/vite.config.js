import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
  // build ลงโฟลเดอร์ที่ FastAPI เสิร์ฟ เครื่องที่รันเว็บจึงไม่ต้องมี Node
  build: { outDir: '../static', emptyOutDir: true },
})
