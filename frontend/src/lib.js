import { useEffect, useState, useSyncExternalStore } from 'react'

export const baht = n => n.toLocaleString('th-TH', { maximumFractionDigits: 0 }) + ' บาท'
export const day = d => (d ? new Date(d + 'T00:00').toLocaleDateString('th-TH', { dateStyle: 'medium' }) : 'ไม่เคยออก')
export const pct = p => (p * 100).toLocaleString('th-TH', { maximumSignificantDigits: 3 }) + '%'

/** จอกว้างพอสำหรับแผงขวาหรือไม่ (เท่ากับ 2xl ของ Tailwind) */
export function useWide() {
  const query = matchMedia('(min-width: 96rem)')
  return useSyncExternalStore(notify => {
    query.addEventListener('change', notify)
    return () => query.removeEventListener('change', notify)
  }, () => query.matches)
}

/** โหลดไฟล์ /data/<name>.json; name = null คือยังไม่ต้องโหลด คืนค่า { data, error, loading } */
export function useData(name) {
  const [state, setState] = useState({})
  useEffect(() => {
    if (!name) return
    const abort = new AbortController()
    fetch(`/data/${name}.json`, { signal: abort.signal })
      .then(async r => {
        if (!r.ok) throw Error('โหลดข้อมูลไม่สำเร็จ ลองใหม่อีกครั้ง')
        setState({ name, data: await r.json() })
      })
      .catch(e => {
        if (e.name !== 'AbortError') setState({ name, error: e instanceof TypeError ? 'เชื่อมต่อเซิร์ฟเวอร์ไม่ได้' : e.message })
      })
    return () => abort.abort()
  }, [name])
  // ผลของไฟล์เก่าไม่นับเป็นผลปัจจุบัน
  return name && state.name === name ? { ...state, loading: false } : { loading: !!name }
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
