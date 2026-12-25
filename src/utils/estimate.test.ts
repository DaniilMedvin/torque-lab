import assert from 'node:assert/strict'
import { test } from 'node:test'
import { plural, total } from './estimate.ts'

test('сумма сметы', () => {
  assert.equal(total([]), 0)
  assert.equal(total([{ price: 1600 }, { price: 4800 }]), 6400)
})

test('склонение', () => {
  const word = (n: number) => plural(n, 'работа', 'работы', 'работ')
  assert.deepEqual([1, 3, 5, 11, 12, 21, 22].map(word), ['работа', 'работы', 'работ', 'работ', 'работ', 'работа', 'работы'])
})
