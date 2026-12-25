import assert from 'node:assert/strict'
import { test } from 'node:test'
import { validateRequest } from './validateRequest.ts'

test('украинский номер проходит в обоих видах', () => {
  for (const phone of ['+380 (00) 000-00-00', '380000000000', '000 000 00 00'])
    assert.deepEqual(validateRequest('Оксана', phone), {}, phone)
})

test('пустые поля', () => {
  assert.deepEqual(Object.keys(validateRequest(' ', ' ')), ['name', 'phone'])
})

test('неверный телефон', () => {
  for (const phone of ['123', '+7 900 000-00-00', '+380 00 000 00 0', '000 000 00 00 доб'])
    assert.ok(validateRequest('Оксана', phone).phone, phone)
})
