import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { check, prizesOf, search, totalPrize, value } from './lottery.js'

const names = { first: 'ที่ 1', last3f: 'หน้า 3', last3b: 'ท้าย 3', last2: 'ท้าย 2', n3_straight3: 'สามตรง', n3_shuffle3: 'สลับ', n3_straight2: 'สองตรง', n3_special: 'พิเศษ' }
const draw = {
  first: [6000000, ['123456']], last3f: [4000, ['123', '777']], last3b: [4000, ['456', '888']], last2: [2000, ['99']],
  n3_straight3: [5000, ['456']], n3_shuffle3: [900, ['465', '654']], n3_straight2: [600, ['99']], n3_special: [200000, ['456000000007']],
}
const wins = (ticket, kind = 'l6') => check(prizesOf(draw, names, kind), ticket).map(w => w.key)

test('สลาก 6 หลัก: ถูกหลายรางวัล และหน้า/ท้ายไม่สลับกัน', () => {
  assert.deepEqual(wins('123456'), ['first', 'last3f', 'last3b'])
  assert.deepEqual(wins('600099'), ['last2'])
  assert.deepEqual(wins('456123'), [])
})

test('เลข 2–3 ตัวเทียบเฉพาะรางวัลที่มีจำนวนหลักเท่ากัน', () => {
  assert.deepEqual([wins('99'), wins('456'), wins('799')], [['last2'], ['last3b'], []])
})

test('สลาก N3', () => {
  assert.deepEqual(wins('456', 'n3'), ['n3_straight3'])
  assert.deepEqual(wins('456000000007', 'n3'), ['n3_straight3', 'n3_special'])
  assert.deepEqual([wins('654000000007', 'n3'), wins('199', 'n3'), wins('991', 'n3')], [['n3_shuffle3'], ['n3_straight2'], []])
  assert.deepEqual(prizesOf(undefined, names, 'n3'), [])
})

test('ค้นเลขตรงทั้งตัวและเลขท้ายของรางวัลที่ 1 โดยไม่ปน N3', () => {
  assert.deepEqual(search({ '2026-01-02': draw }, names, '456').map(r => r.prize), ['ที่ 1', 'ท้าย 3'])
})

test('รวมเงินเฉพาะสลากเต็มใบ', () => {
  const row = (ticket, ...prices) => ({ ticket, wins: prices.map(price => ({ price })) })
  assert.equal(totalPrize('l6', [row('763895', 6000000, 2000), row('000000'), row('52', 2000), row('449', 4000)]), 6002000)
  assert.equal(totalPrize('n3', [row('895', 2934), row('895000002669', 407266, 2934)]), 413134)
})

test('ความคุ้มค่า', () => {
  const v = value({ last2: ['ท้าย 2', 1, 2, 2000] }, 80, 10)
  assert.deepEqual([v.cost, Math.round(v.back), Math.round(v.net), v.prizes[0].oneIn], [800, 200, -600, 100])
})

test('ข้อมูลจริงที่ lottery.py เขียน ใช้กับกติกาได้', () => {
  const load = name => JSON.parse(readFileSync(new URL(`../../static/data/${name}.json`, import.meta.url)))
  const meta = load('meta'), draws = load('draws')
  assert.equal(Math.round(value(meta.prizes, meta.ticketPrice, 10).back), 480)
  const won = (kind, ticket) => check(prizesOf(draws['2025-12-16'], meta.names, kind), ticket).map(w => w.key)
  assert.deepEqual(won('l6', '763895'), ['first'])
  assert.deepEqual(won('n3', '895000002669'), ['n3_straight3', 'n3_special'])
})
