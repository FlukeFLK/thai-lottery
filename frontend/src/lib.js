import { useEffect, useState, useSyncExternalStore } from 'react'

export const baht = n => n.toLocaleString('th-TH', { maximumFractionDigits: 0 }) + ' บาท'
export const day = d => (d ? new Date(d + 'T00:00').toLocaleDateString('th-TH', { dateStyle: 'medium' }) : 'ไม่เคยออก')
export const pct = p => (p * 100).toLocaleString('th-TH', { maximumSignificantDigits: 3 }) + '%'

/** เลข 2–3 ตัวของสลาก 6 หลักยังไม่ใช่สลากทั้งใบ จึงไม่รวมเป็นเงินที่ได้ */
export const isPartial = (kind, ticket) => kind === 'l6' && ticket.length < 6
export const totalPrize = (kind, results) =>
  results.filter(r => !isPartial(kind, r.ticket)).flatMap(r => r.wins).reduce((sum, w) => sum + w.price, 0)

/** จอกว้างพอสำหรับแผงขวาหรือไม่ (เท่ากับ 2xl ของ Tailwind) */
export function useWide() {
  const query = matchMedia('(min-width: 96rem)')
  return useSyncExternalStore(notify => {
    query.addEventListener('change', notify)
    return () => query.removeEventListener('change', notify)
  }, () => query.matches)
}

/** โหลดข้อมูลจาก API; query = null คือยังไม่ต้องโหลด คืนค่า { data, error, loading } */
export function useApi(path, query = '') {
  const url = query === null ? null : `/api/${path}?${new URLSearchParams(query)}`
  const [state, setState] = useState({})
  useEffect(() => {
    if (!url) return
    const abort = new AbortController()
    fetch(url, { signal: abort.signal })
      .then(async r => {
        if (r.status === 429) throw Error('เรียกถี่เกินไป รอ 1 นาทีแล้วลองใหม่')
        if (!r.ok) throw Error('โหลดข้อมูลไม่สำเร็จ ลองใหม่อีกครั้ง')
        setState({ url, data: await r.json() })
      })
      .catch(e => {
        if (e.name !== 'AbortError') setState({ url, error: e instanceof TypeError ? 'เชื่อมต่อเซิร์ฟเวอร์ไม่ได้' : e.message })
      })
    return () => abort.abort()
  }, [url])
  // ผลของ url เก่าไม่นับเป็นผลปัจจุบัน
  return url && state.url === url ? { ...state, loading: false } : { loading: !!url }
}

/** เส้นทางแบบ #page?key=value */
export function useRoute() {
  const read = () => {
    const [page, query] = location.hash.slice(1).split('?')
    return { page, params: Object.fromEntries(new URLSearchParams(query)), key: location.hash }
  }
  const [route, setRoute] = useState(read)
  useEffect(() => {
    const update = () => { setRoute(read()); scrollTo(0, 0) }
    addEventListener('hashchange', update)
    return () => removeEventListener('hashchange', update)
  }, [])
  return route
}
