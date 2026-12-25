import { ChevronDown, CircleAlert, LoaderCircle } from 'lucide-react'
import { motion } from 'motion/react'

export function Panel({ icon: Icon, title, children }) {
  return (
    <section className="card p-4 sm:p-6">
      <h2 className="mb-5 flex items-center gap-2.5 text-lg font-semibold"><Icon className="size-5 text-gold" aria-hidden />{title}</h2>
      {children}
    </section>
  )
}

export function Field({ label, className = '', children }) {
  return <label className={`block text-sm text-soft ${className}`}><span className="mb-1.5 block">{label}</span>{children}</label>
}

export function Select(props) {
  return (
    <span className="relative block">
      <select {...props} className="field appearance-none pr-10 text-base" />
      <ChevronDown className="pointer-events-none absolute top-1/2 right-3 size-5 -translate-y-1/2" aria-hidden />
    </span>
  )
}

export function Button({ className = '', ...props }) {
  return <button {...props} className={`gold min-h-12 rounded-xl px-6 shadow-lg shadow-gold/10 transition hover:brightness-110 active:scale-[.98] ${className}`} />
}

/** แสดงสถานะโหลด/ผิดพลาด แล้วค่อยเรียก children(data) */
export function Async({ state, children }) {
  if (state.error) return <p role="alert" className="mt-4 flex items-center gap-2 text-[#ff9d8a]"><CircleAlert className="size-5" aria-hidden />{state.error}</p>
  if (state.loading) return <p className="flex items-center gap-2 py-8 text-soft"><LoaderCircle className="size-5 animate-spin" aria-hidden />กำลังโหลด…</p>
  return state.data ? <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>{children(state.data)}</motion.div> : null
}

export function Table({ heads, rows }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left">
        <thead><tr className="border-b border-line text-sm text-soft">
          {heads.map((h, i) => <th key={h} scope="col" className={`px-2 py-2.5 font-normal ${i ? 'text-right' : ''}`}>{h}</th>)}
        </tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-b border-white/5 last:border-0 hover:bg-white/3">
              {r.map((c, j) => <td key={j} className={`px-2 py-3 ${j ? 'text-right tabular-nums' : ''}`}>{c}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export const Num = ({ children }) => <b className="font-semibold tracking-wider tabular-nums">{children}</b>
export const Heading = ({ children }) => <h3 className="mt-7 mb-2 font-semibold">{children}</h3>
export const Note = ({ children }) => <p className="my-4 rounded-xl border border-gold/25 bg-gold/10 px-4 py-3 text-sm leading-relaxed">{children}</p>
export const Soft = ({ children }) => <p className="my-3 text-sm text-soft">{children}</p>

/** ตัวเลขรางวัลเป็นลูกบอลทอง */
export function Balls({ number }) {
  return (
    <span role="img" aria-label={number} className="flex gap-1.5">
      {[...number].map((d, i) => (
        <motion.span key={i + number} aria-hidden initial={{ scale: 0, rotate: -90 }} animate={{ scale: 1, rotate: 0 }} transition={{ delay: i * 0.07, type: 'spring', stiffness: 260, damping: 18 }}
          className="grid size-10 place-items-center rounded-full bg-radial-[at_35%_25%] from-[#fff0d0] via-[#ffc470] to-[#c97a1e] text-xl font-semibold text-on-gold shadow-lg shadow-black/30 sm:size-13 sm:text-2xl">{d}</motion.span>
      ))}
    </span>
  )
}
