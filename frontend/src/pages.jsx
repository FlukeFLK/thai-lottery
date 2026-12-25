import { Calculator, ChartColumn, Search, TicketCheck, WandSparkles } from 'lucide-react'
import { useState } from 'react'
import { baht, day, pct, useData } from './lib.js'
import { check, isPartial, prizesOf, search, totalPrize, value } from './lottery.js'
import { Async, Button, Field, Heading, Note, Num, Panel, Select, Soft, Table } from './ui.jsx'

const options = map => Object.entries(map).map(([k, v]) => <option key={k} value={k}>{v}</option>)

// ชนิดสลาก: รูปแบบเลขที่รับ, คำอธิบาย, ตัวอย่าง
const TICKETS = {
  l6: [/^([0-9]{6}|[0-9]{2,3})$/, 'เลข 6 หลักตรวจครบทุกรางวัล หรือใส่แค่ 2–3 ตัวก็ได้ (หลายเลขคั่นด้วยเว้นวรรค)', '123456 654321 52'],
  n3: [/^([0-9]{3}|[0-9]{12})$/, 'เลข 3 หลัก หรือหมายเลขสลาก 12 หลักถ้าจะตรวจรางวัลพิเศษด้วย (หลายเลขคั่นด้วยเว้นวรรค)', '895 895000002669'],
}

function Check({ meta, params }) {
  const [date, setDate] = useState(meta.dates.includes(params.date) ? params.date : meta.dates[0])
  const [kind, setKind] = useState('l6')
  const [text, setText] = useState('')
  const [tickets, setTickets] = useState([])
  const [invalid, setInvalid] = useState(false)
  const [format, hint, sample] = TICKETS[kind]
  const draws = useData('draws')
  const prizes = draws.data && prizesOf(draws.data[date], meta.names, kind)
  // เปลี่ยนงวดแล้วตรวจเลขชุดเดิมกับงวดใหม่ให้ทันที
  const results = prizes?.length ? tickets.map(ticket => ({ ticket, wins: check(prizes, ticket) })) : []

  const submit = e => {
    e.preventDefault()
    const list = text.split(/[\s,]+/).filter(Boolean)
    const bad = !list.length || list.length > 100 || list.some(t => !format.test(t))
    setInvalid(bad)
    setTickets(bad ? [] : list)
  }
  const hits = new Set(results.flatMap(r => r.wins).map(w => w.key + w.number))

  return (
    <Panel icon={TicketCheck} title="ตรวจรางวัล">
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Field label="งวดวันที่"><Select value={date} onChange={e => setDate(e.target.value)}>{meta.dates.map(d => <option key={d} value={d}>{day(d)}</option>)}</Select></Field>
        <Field label="ชนิดสลาก"><Select value={kind} onChange={e => { setKind(e.target.value); setTickets([]); setInvalid(false) }}>{options({ l6: 'สลาก 6 หลัก', n3: 'สลาก N3' })}</Select></Field>
        <Field label={hint} className="sm:col-span-2"><textarea value={text} onChange={e => setText(e.target.value)} rows="2" inputMode="numeric" required aria-invalid={invalid} placeholder={sample} className="field text-lg tracking-wider" /></Field>
        <Button className="sm:col-span-2 sm:justify-self-start">ตรวจรางวัล</Button>
      </form>
      {/* ให้โปรแกรมอ่านหน้าจออ่านเฉพาะผลตรวจ ไม่ใช่เลขรางวัลทั้งงวด */}
      <div aria-live="polite">
        {invalid && <Note>เลขไม่ถูกรูปแบบ: {hint} ไม่เกิน 100 เลข</Note>}
        {prizes?.length === 0 && <Note>งวดนี้ไม่มีผลสลาก N3 (เริ่มงวด 1 พ.ย. 2567 และผลงวดใหม่อาจประกาศช้ากว่า)</Note>}
        {results.length > 0 && <Wins results={results} kind={kind} prizes={prizes.length} />}
      </div>
      <Async state={draws}>{() => prizes.length > 0 && (
        <>
          <Heading>ผลทุกรางวัล งวด {day(date)}</Heading>
          <div className="space-y-3">
            {prizes.map(p => (
              <div key={p.key} className="rounded-xl bg-raised/60 p-4">
                <p className="mb-2 flex flex-wrap justify-between gap-x-4"><b className="font-medium">{p.prize}</b><span className="text-sm text-gold">{baht(p.price)}</span></p>
                <div className={`flex flex-wrap gap-x-3 gap-y-1 tabular-nums ${p.numbers.length < 3 ? 'text-2xl font-semibold tracking-wider' : 'tracking-wide'}`}>
                  {p.numbers.map((n, i) => hits.has(p.key + n) ? <mark key={i} className="gold rounded-md px-2">{n}</mark> : <span key={i}>{n}</span>)}
                </div>
              </div>
            ))}
          </div>
        </>
      )}</Async>
    </Panel>
  )
}

function Wins({ results, kind, prizes }) {
  const partial = t => isPartial(kind, t)
  const total = totalPrize(kind, results)
  const miss = t => partial(t) ? `ไม่ตรงกับรางวัลเลข ${t.length} ตัว`
    : kind === 'n3' && t.length === 3 ? 'ไม่ถูกรางวัล (ยังไม่ได้ตรวจรางวัลพิเศษ)' : `ไม่ถูกรางวัล (ตรวจครบ ${prizes} รางวัล)`
  return (
    <div className="mt-6">
      <p className={`rounded-xl px-4 py-4 text-lg font-semibold ${total ? 'gold' : 'bg-raised'}`}>
        {total ? `ถูกรางวัลรวม ${baht(total)}` : results.some(r => r.wins.length) ? 'มีเลขตรงรางวัล' : 'ไม่ถูกรางวัล'}
      </p>
      <Table heads={['เลข', 'ผล', 'เงินรางวัล']} rows={results.flatMap(r => r.wins.length
        ? r.wins.map(w => [<Num>{r.ticket}</Num>, (partial(r.ticket) ? 'ตรงกับ' : '') + w.prize, baht(w.price)])
        : [[<Num>{r.ticket}</Num>, miss(r.ticket), '–']])} />
      <Soft>เงินรางวัลก่อนหักอากรแสตมป์ โปรดตรวจกับสำนักงานสลากฯ อีกครั้งก่อนขึ้นเงิน</Soft>
    </div>
  )
}

function Predict({ meta }) {
  const [prize, setPrize] = useState('last2')
  return (
    <Panel icon={WandSparkles} title="ทำนายงวดหน้า">
      <Field label="รางวัล"><Select value={prize} onChange={e => setPrize(e.target.value)}>{Object.entries(meta.prizes).map(([k, [name]]) => <option key={k} value={k}>{name}</option>)}</Select></Field>
      <Async state={useData('predict')}>{({ [prize]: r }) => (
        <>
          <Note>หวยออกแบบสุ่ม ทุกเลขมีโอกาสจริงเท่ากันคือ <b>{pct(r.chance)}</b> ต่องวด อันดับนี้มาจากความถี่ในอดีต ไม่ได้เพิ่มโอกาสถูก</Note>
          <Table heads={['เลขที่โมเดลเลือก', 'คะแนนจากสถิติ', 'โอกาสจริง']} rows={r.picks.map(p => [<Num>{p.number}</Num>, p.score.toFixed(2) + ' เท่า', pct(r.chance)])} />
          {r.backtest ? (
            <>
              <Heading>ทดสอบย้อนหลัง {r.backtest.draws} งวด</Heading>
              <div className="grid gap-3 sm:grid-cols-2">
                <Stat label="ใช้ 10 เลขที่โมเดลเลือกทุกงวด" value={`ถูก ${r.backtest.hits} ครั้ง`} />
                <Stat label="สุ่มเลือก 10 เลข คาดว่าจะถูก" value={`${r.backtest.expected.toLocaleString('th-TH', { maximumSignificantDigits: 3 })} ครั้ง`} />
              </div>
            </>
          ) : <Soft>เลขข้างเคียงคำนวณจากเลขที่โมเดลเลือกให้รางวัลที่ 1 (±1)</Soft>}
        </>
      )}</Async>
    </Panel>
  )
}

const Stat = ({ label, value }) => <div className="rounded-xl bg-raised p-4"><p className="text-sm text-soft">{label}</p><p className="mt-1 text-2xl font-semibold">{value}</p></div>

// ไล่จากมืด (น้อย) ไปสว่าง (มาก) เฉดเดียว
const HEAT = ['bg-[#2f2a24] text-ink', 'bg-[#573d1c] text-ink', 'bg-[#855619] text-white', 'bg-[#e09a3a] text-on-gold', 'bg-[#ffdca3] text-on-gold']

function Stats({ meta }) {
  const [kind, setKind] = useState('last2')
  const [picked, setPicked] = useState(null)
  return (
    <Panel icon={ChartColumn} title="สถิติย้อนหลัง">
      <Field label="ประเภท"><Select value={kind} onChange={e => { setKind(e.target.value); setPicked(null) }}>{options(meta.stats)}</Select></Field>
      <Async state={useData('stats')}>{({ [kind]: r }) => {
        const two = r.numbers.length === 100
        const max = Math.max(1, ...r.numbers.map(n => n.count))
        const heads = ['เลข', 'ออก (ครั้ง)', 'ล่าสุด', 'ผ่านมาแล้ว (งวด)']
        const top = key => [...r.numbers].sort((a, b) => key(b) - key(a)).slice(0, 10).map(n => [<Num>{n.number}</Num>, n.count, day(n.last), n.ago ?? '–'])
        return (
          <>
            <Soft>จาก {r.draws} งวด แต่ละเลขควรออกเฉลี่ย {r.expected.toFixed(2)} ครั้ง</Soft>
            {two && (
              <>
                <div className="grid grid-cols-10 gap-0.5 sm:gap-1">
                  {r.numbers.map(n => (
                    <button key={n.number} onClick={() => setPicked(n)} onPointerEnter={() => setPicked(n)} onFocus={() => setPicked(n)} aria-label={`เลข ${n.number} ออก ${n.count} ครั้ง`}
                      className={`rounded-md py-1 leading-tight tabular-nums hover:outline-2 hover:outline-ink sm:py-2 ${HEAT[Math.floor(n.count / max * 4)]}`}>
                      {n.number}<small className="block text-[.7rem]">{n.count}</small>
                    </button>
                  ))}
                </div>
                <p className="mt-3 text-sm" aria-live="polite">{picked ? <>เลข <Num>{picked.number}</Num> ออก {picked.count} ครั้ง ล่าสุด {day(picked.last)}</> : 'ตัวเลขเล็กคือจำนวนครั้งที่ออก แตะเลขเพื่อดูรายละเอียด'}</p>
              </>
            )}
            <Heading>ออกบ่อยที่สุด</Heading>
            <Table heads={heads} rows={top(n => n.count)} />
            {two ? <><Heading>ไม่ออกนานที่สุด</Heading><Table heads={heads} rows={top(n => n.ago ?? Infinity)} /></>
              : <Soft>มี {r.numbers.filter(n => !n.count).length} เลขจาก 1,000 ที่ยังไม่เคยออกในช่วงนี้</Soft>}
          </>
        )
      }}</Async>
    </Panel>
  )
}

function Find({ meta, params }) {
  const q = /^[0-9]{2,6}$/.test(params.q) ? params.q : ''
  return (
    <Panel icon={Search} title="ค้นประวัติเลข">
      <form onSubmit={e => { e.preventDefault(); location.hash = 'search?q=' + new FormData(e.target).get('q') }} className="flex flex-wrap items-end gap-3">
        <Field label="เลข 2–6 หลัก" className="min-w-48 flex-1"><input name="q" defaultValue={q} inputMode="numeric" pattern="[0-9]{2,6}" title="ตัวเลข 2–6 หลัก" maxLength="6" required placeholder="เช่น 52" className="field text-lg tracking-wider" /></Field>
        <Button>ค้นหา</Button>
      </form>
      <Soft>ค้นเลขที่ตรงทั้งตัวในทุกรางวัล และเลขลงท้ายของรางวัลที่ 1</Soft>
      <div aria-live="polite">
        <Async state={useData(q ? 'draws' : null)}>{draws => {
          const r = search(draws, meta.names, q)
          return r.length
            ? <><Heading>พบ {q} จำนวน {r.length} ครั้ง</Heading><Table heads={['งวด', 'รางวัล', 'เลขที่ออก']} rows={r.map(x => [day(x.date), x.prize, <Num>{x.number}</Num>])} /></>
            : <Note>ไม่พบเลข {q} ในฐานข้อมูล</Note>
        }}</Async>
      </div>
    </Panel>
  )
}

function Value({ meta }) {
  const [tickets, setTickets] = useState('1')
  const valid = /^[0-9]+$/.test(tickets) && +tickets >= 1 && +tickets <= 10000
  const r = valid && value(meta.prizes, meta.ticketPrice, +tickets)
  return (
    <Panel icon={Calculator} title="คำนวณความคุ้มค่า">
      <Field label={`จำนวนใบที่ซื้อ (ใบละ ${meta.ticketPrice} บาท)`}><input type="number" min="1" max="10000" value={tickets} onChange={e => setTickets(e.target.value)} aria-invalid={!valid} className="field text-lg" /></Field>
      {!valid ? <Note>ใส่จำนวน 1–10,000 ใบ</Note> : (
        <>
          <div className="mt-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label="เงินที่จ่าย" value={baht(r.cost)} />
            <Stat label="ได้คืนเฉลี่ย" value={baht(r.back)} />
            <Stat label="ขาดทุนเฉลี่ย" value={baht(-r.net)} />
            <Stat label="โอกาสถูกอย่างน้อย 1 รางวัล" value={pct(r.winAny)} />
          </div>
          <Heading>โอกาสแยกตามรางวัล</Heading>
          <Table heads={['รางวัล', 'เงินรางวัล', '1 ใบ', 'ทั้งหมดที่ซื้อ']} rows={r.prizes.map(p => [p.prize, baht(p.price), '1 ใน ' + p.oneIn.toLocaleString('th-TH'), pct(p.any)])} />
          <Soft>คิดจากการซื้อเลขสุ่มแต่ละใบ ก่อนหักอากรแสตมป์</Soft>
        </>
      )}
    </Panel>
  )
}

export const PAGES = {
  check: { label: 'ตรวจรางวัล', about: 'สลาก 6 หลักและ N3', icon: TicketCheck, view: Check },
  predict: { label: 'ทำนายงวดหน้า', about: '10 เลขจากสถิติ', icon: WandSparkles, view: Predict },
  stats: { label: 'สถิติ', about: 'เลขออกบ่อยและหายไปนาน', icon: ChartColumn, view: Stats },
  search: { label: 'ค้นเลข', about: 'เลขนี้เคยออกงวดไหน', icon: Search, view: Find },
  value: { label: 'ความคุ้มค่า', about: 'โอกาสถูกและเงินที่ได้คืน', icon: Calculator, view: Value },
}
