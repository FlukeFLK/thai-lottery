// กติกาตรวจรางวัลและคำนวณในเบราว์เซอร์ ต้องให้ผลตรงกับ check/search/value ใน lottery.py

/** รางวัลของงวดเดียว เฉพาะชนิดสลากที่เลือก เรียงจากรางวัลใหญ่ */
export const prizesOf = (draw = {}, names, kind) =>
  Object.keys(names).filter(key => draw[key] && key.startsWith('n3_') === (kind === 'n3'))
    .map(key => ({ key, prize: names[key], price: draw[key][0], numbers: [...draw[key][1]].sort() }))

// ส่วนของเลขบนสลากที่ใช้เทียบ รางวัลที่ไม่อยู่ในนี้เทียบทั้งใบ
const PART = {
  last3f: t => t.slice(0, 3), last3b: t => t.slice(-3), last2: t => t.slice(-2),
  n3_straight3: t => t.slice(0, 3), n3_shuffle3: t => t.slice(0, 3), n3_straight2: t => t.slice(1, 3),
}

/** รางวัลที่เลขนี้ถูก; สลาก 6 หลักที่ใส่แค่ 2–3 ตัวเทียบเฉพาะรางวัลที่มีจำนวนหลักเท่ากัน */
export const check = (prizes, ticket) => prizes.flatMap(({ key, prize, price, numbers }) => {
  const part = PART[key]?.(ticket) ?? ticket
  return numbers
    .filter(n => n === part && (key.startsWith('n3_') || ticket.length === 6 || n.length === ticket.length))
    .map(number => ({ key, prize, price, number }))
})

/** เลข 2–3 ตัวของสลาก 6 หลักยังไม่ใช่สลากทั้งใบ จึงไม่รวมเป็นเงินที่ได้ */
export const isPartial = (kind, ticket) => kind === 'l6' && ticket.length < 6
export const totalPrize = (kind, results) =>
  results.filter(r => !isPartial(kind, r.ticket)).flatMap(r => r.wins).reduce((sum, w) => sum + w.price, 0)

/** เลขที่ตรงทั้งตัว หรือเป็นเลขลงท้ายของรางวัลที่ 1 ใหม่ไปเก่า */
export const search = (draws, names, q) => Object.entries(draws).flatMap(([date, draw]) =>
  prizesOf(draw, names, 'l6').flatMap(({ key, prize, numbers }) =>
    numbers.filter(n => n === q || (key === 'first' && n.endsWith(q))).map(number => ({ date, prize, number }))))

/** ค่าเฉลี่ยทางทฤษฎีเมื่อซื้อเลขสุ่ม `tickets` ใบ */
export function value(prizes, ticketPrice, tickets) {
  const rows = Object.values(prizes).map(([prize, count, digits, price]) => ({ prize, price, chance: count / 10 ** digits }))
  const cost = tickets * ticketPrice
  const back = tickets * rows.reduce((sum, r) => sum + r.chance * r.price, 0)
  const lose = rows.reduce((p, r) => p * (1 - r.chance), 1)
  return {
    cost, back, net: back - cost, winAny: 1 - lose ** tickets,
    prizes: rows.map(r => ({ prize: r.prize, price: r.price, oneIn: Math.round(1 / r.chance), any: 1 - (1 - r.chance) ** tickets })),
  }
}
