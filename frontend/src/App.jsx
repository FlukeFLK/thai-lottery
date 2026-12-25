import { Clover, Database, House, Search } from 'lucide-react'
import { MotionConfig, motion } from 'motion/react'
import Home, { Highlights } from './Home.jsx'
import { day, useApi, useRoute } from './lib.js'
import { PAGES } from './pages.jsx'
import { Async } from './ui.jsx'

const NAV = [['', { label: 'หน้าแรก', icon: House }], ...Object.entries(PAGES)]

export default function App() {
  const route = useRoute()
  const meta = useApi('meta')
  const page = PAGES[route.page] ? route.page : ''
  const View = PAGES[page]?.view
  return (
    <MotionConfig reducedMotion="user">
      <div className="mx-auto flex max-w-[1760px] gap-6 px-4 pb-28 lg:pb-8">
        <Sidebar page={page} dates={meta.data?.dates} />
        <div className="min-w-0 flex-1">
          <Topbar />
          <div className="flex gap-6">
            <motion.main key={route.key} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }} className="min-w-0 flex-1">
              {View ? <Async state={meta}>{m => <View meta={m} params={route.params} />}</Async> : <Home />}
            </motion.main>
            <Highlights />
          </div>
        </div>
      </div>
      <nav aria-label="เมนูหลัก" className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-6 border-t border-line bg-panel/95 pb-[env(safe-area-inset-bottom)] backdrop-blur lg:hidden">
        {NAV.map(([id, { label, icon: Icon }]) => (
          <a key={id} href={'#' + id} aria-current={page === id ? 'page' : undefined} className={`flex min-h-16 flex-col items-center justify-center gap-1 px-0.5 text-center text-[.7rem] leading-tight ${page === id ? 'text-gold' : 'text-soft'}`}><Icon className="size-5" aria-hidden />{label.replace('งวดหน้า', '')}</a>
        ))}
      </nav>
    </MotionConfig>
  )
}

const Logo = () => <a href="#" className="flex items-center gap-2 text-xl font-semibold"><Clover className="size-6 text-gold" aria-hidden /><span>เลข<span className="text-gold">ทอง</span></span></a>

function Sidebar({ page, dates }) {
  return (
    <div className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col gap-3 overflow-y-auto py-4 lg:flex">
      <div className="card flex min-h-14 items-center px-4"><Logo /></div>
      <nav aria-label="เมนูหลัก" className="space-y-1.5">
        {NAV.map(([id, { label, icon: Icon }]) => (
          <a key={id} href={'#' + id} aria-current={page === id ? 'page' : undefined} className={`relative flex min-h-12 items-center gap-3 rounded-xl px-4 ${page === id ? 'font-medium' : 'text-soft hover:bg-panel hover:text-ink'}`}>
            {page === id && <motion.span layoutId="nav" className="absolute inset-0 rounded-xl border border-gold/30 bg-linear-to-r from-[#6d4f2b] to-[#3d3127]" />}
            <Icon className="relative size-5 text-gold" aria-hidden /><span className="relative">{label}</span>
          </a>
        ))}
      </nav>
      {dates?.length > 0 && (
        <div className="card mt-auto p-4 text-sm text-soft">
          <p className="mb-1 flex items-center gap-2 font-medium text-ink"><Database className="size-4 text-gold" aria-hidden />ข้อมูล {dates.length} งวด</p>
          {day(dates.at(-1))} – {day(dates[0])}<br />จากสำนักงานสลากกินแบ่งรัฐบาล
        </div>
      )}
    </div>
  )
}

function Topbar() {
  return (
    <header className="sticky top-0 z-10 -mx-4 mb-4 flex items-center gap-3 bg-bg/90 px-4 py-4 backdrop-blur">
      <div className="lg:hidden"><Logo /></div>
      <form role="search" onSubmit={e => { e.preventDefault(); location.hash = 'search?q=' + new FormData(e.target).get('q'); e.target.reset() }} className="relative ml-auto w-44 sm:w-72 lg:ml-0">
        <Search className="pointer-events-none absolute top-1/2 left-3.5 size-5 -translate-y-1/2 text-soft" aria-hidden />
        <input name="q" aria-label="ค้นเลข 2–6 หลัก" inputMode="numeric" pattern="[0-9]{2,6}" title="ตัวเลข 2–6 หลัก" maxLength="6" required placeholder="ค้นเลข…" className="field pl-11" />
      </form>
      <a href="#check" className="gold ml-auto hidden min-h-12 items-center rounded-xl px-5 hover:brightness-110 sm:flex">ตรวจรางวัล</a>
    </header>
  )
}
