import { ArrowRight, ChevronLeft, ChevronRight, Flame, Hourglass, LayoutGrid, Sparkles, Ticket } from 'lucide-react'
import { motion } from 'motion/react'
import { useRef, useState } from 'react'
import { day, useData, useWide } from './lib.js'
import { PAGES } from './pages.jsx'
import { Async, Balls } from './ui.jsx'
import Wheel from './Wheel.jsx'

// สีการ์ดเป็นของตกแต่ง วนตามลำดับ ไม่ได้สื่อความหมาย
const TINTS = ['from-[#6b4708]', 'from-[#0c5673]', 'from-[#7a1f33]', 'from-[#12602f]', 'from-[#4b2f86]', 'from-[#7d3413]']

export default function Home() {
  const recent = useData('recent')
  return (
    <div className="space-y-8">
      <Async state={recent}>{({ draws }) => draws.length ? <Hero draw={draws[0]} /> : <p className="card p-8">กำลังดึงข้อมูลครั้งแรก รอสักครู่แล้วโหลดหน้านี้ใหม่</p>}</Async>
      {recent.data && <Recent draws={recent.data.draws} />}
      <section>
        <h2 className="mb-3 flex items-center gap-2 font-semibold"><LayoutGrid className="size-5 text-gold" aria-hidden />เครื่องมือ</h2>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
          {Object.entries(PAGES).map(([id, { label, about, icon: Icon }]) => (
            <motion.a key={id} href={'#' + id} whileHover={{ y: -4 }} className="card block p-4 hover:border-gold/40">
              <span className="gold mb-3 grid size-11 place-items-center rounded-xl"><Icon className="size-5" aria-hidden /></span>
              <b className="block font-medium">{label}</b><span className="text-sm text-soft">{about}</span>
            </motion.a>
          ))}
        </div>
      </section>
    </div>
  )
}

function Hero({ draw }) {
  return (
    <section className="relative overflow-hidden rounded-3xl bg-linear-to-r from-[#2c2620] via-[#5d421f] to-[#c98a3a] p-6 sm:p-10">
      <Wheel className="absolute -right-24 -bottom-28 size-72 opacity-35 sm:-right-10 sm:-bottom-16 sm:size-96 sm:opacity-100" />
      <div className="relative">
        <p className="inline-flex items-center gap-2 rounded-lg bg-black/30 px-3 py-1.5 text-sm font-medium"><Ticket className="size-4 text-gold" aria-hidden />งวด {day(draw.date)}</p>
        <h1 className="mt-4 text-2xl leading-snug font-semibold sm:text-4xl sm:leading-snug">รางวัลที่ 1</h1>
        <div className="mt-3"><Balls number={draw.first[0]} /></div>
        <dl className="mt-5 flex flex-wrap gap-x-8 gap-y-2">
          {[['เลขท้าย 2 ตัว', draw.last2], ['เลขหน้า 3 ตัว', draw.last3f], ['เลขท้าย 3 ตัว', draw.last3b]].map(([label, numbers]) => (
            <div key={label}><dt className="text-sm text-white/80">{label}</dt><dd className="text-xl font-semibold tracking-wider tabular-nums">{numbers.join('  ')}</dd></div>
          ))}
        </dl>
        <a href="#check" className="gold mt-7 inline-flex min-h-12 items-center gap-2 rounded-xl px-6 transition hover:brightness-110">ตรวจรางวัล<ArrowRight className="size-5" aria-hidden /></a>
      </div>
    </section>
  )
}

function Recent({ draws }) {
  const row = useRef(null)
  const scroll = dir => row.current.scrollBy({ left: dir * row.current.clientWidth * 0.8, behavior: 'smooth' })
  return (
    <section>
      <div className="mb-3 flex items-center gap-2">
        <h2 className="mr-auto flex items-center gap-2 font-semibold"><Sparkles className="size-5 text-gold" aria-hidden />งวดล่าสุด</h2>
        {[[-1, ChevronLeft, 'เลื่อนไปงวดใหม่กว่า'], [1, ChevronRight, 'เลื่อนไปงวดเก่ากว่า']].map(([dir, Icon, label]) => (
          <button key={dir} onClick={() => scroll(dir)} aria-label={label} className="grid size-11 place-items-center rounded-xl bg-raised hover:bg-line"><Icon className="size-5" aria-hidden /></button>
        ))}
      </div>
      <div ref={row} className="no-bar -mx-4 flex snap-x scroll-px-4 gap-3 overflow-x-auto px-4 pt-1 pb-2 lg:mx-0 lg:scroll-px-0 lg:px-0">
        {draws.map((d, i) => (
          <motion.article key={d.date} initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(i, 6) * 0.05 }}
            className={`w-44 shrink-0 snap-start rounded-2xl border border-white/5 bg-linear-to-b ${TINTS[i % TINTS.length]} to-panel to-60% p-4 text-center`}>
            <p className="text-sm">{day(d.date)}</p>
            <p className="mt-4 text-xs text-white/80">รางวัลที่ 1</p>
            <p className="text-2xl font-semibold tracking-widest tabular-nums">{d.first[0]}</p>
            <p className="mt-3 border-t border-white/10 pt-3 text-xs text-soft">ท้าย 2 ตัว</p>
            <p className="text-xl font-semibold text-gold tabular-nums">{d.last2[0]}</p>
            <a href={`#check?date=${d.date}`} aria-label={`ดูผลงวด ${day(d.date)}`} className="gold mt-3 grid min-h-11 place-items-center rounded-xl text-sm hover:brightness-110">ดูผลทั้งหมด</a>
          </motion.article>
        ))}
      </div>
    </section>
  )
}

/** แผงขวา: เลขเด่นจากสถิติเลขท้าย 2 ตัว */
export function Highlights() {
  const [tab, setTab] = useState('hot')
  const wide = useWide()
  const state = useData(wide ? 'stats' : null) // จอเล็กไม่แสดงแผงนี้ จึงไม่ต้องโหลด
  const TABS = { hot: ['ออกบ่อย', Flame, n => n.count], cold: ['ไม่ออกนาน', Hourglass, n => n.ago ?? Infinity] }
  if (!wide) return null
  return (
    <aside className="card sticky top-24 max-h-[calc(100vh-7rem)] w-72 shrink-0 self-start overflow-y-auto p-4" aria-label="เลขเด่น">
      <h2 className="font-semibold">เลขท้าย 2 ตัว</h2>
      <div className="my-3 grid grid-cols-2 gap-1 rounded-xl bg-bg p-1">
        {Object.entries(TABS).map(([id, [label, Icon]]) => (
          <button key={id} onClick={() => setTab(id)} aria-pressed={tab === id} className={`flex min-h-10 items-center justify-center gap-1.5 rounded-lg text-sm ${tab === id ? 'gold' : 'text-soft hover:text-ink'}`}><Icon className="size-4" aria-hidden />{label}</button>
        ))}
      </div>
      <Async state={state}>{({ last2: r }) => (
        <ol className="space-y-2">
          {[...r.numbers].sort((a, b) => TABS[tab][2](b) - TABS[tab][2](a)).slice(0, 9).map(n => (
            <li key={n.number}>
              <a href={`#search?q=${n.number}`} className="flex items-center gap-3 rounded-xl bg-raised p-2.5 hover:bg-line">
                <span className="grid size-11 place-items-center rounded-full border-2 border-gold font-semibold tabular-nums">{n.number}</span>
                <span className="text-sm">{tab === 'hot' ? `ออก ${n.count} ครั้ง` : n.ago === null ? 'ยังไม่เคยออก' : `ไม่ออกมา ${n.ago} งวด`}<span className="block text-xs text-soft">{n.last ? 'ล่าสุด ' + day(n.last) : `ใน ${r.draws} งวด`}</span></span>
              </a>
            </li>
          ))}
        </ol>
      )}</Async>
    </aside>
  )
}
