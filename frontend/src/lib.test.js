import assert from 'node:assert/strict'
import test from 'node:test'
import { totalPrize } from './lib.js'

const row = (ticket, ...prices) => ({ ticket, wins: prices.map(price => ({ price })) })

test('รวมทุกรางวัลของสลากเต็มใบ แต่ไม่รวมเลข 2–3 ตัว', () => {
  assert.equal(totalPrize('l6', [row('763895', 6000000, 2000), row('000000'), row('52', 2000), row('449', 4000)]), 6002000)
})

test('เลข 3 หลักของ N3 คือสลากเต็มใบ', () => {
  assert.equal(totalPrize('n3', [row('895', 2934), row('895000002669', 407266, 2934)]), 413134)
})
