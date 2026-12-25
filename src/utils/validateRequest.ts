export interface RequestErrors {
  name?: string
  phone?: string
}

export function validateRequest(name: string, phone: string): RequestErrors {
  const errors: RequestErrors = {}
  const digits = phone.replace(/\D/g, '')

  if (!name.trim()) errors.name = 'Напишите, как к вам обращаться'

  if (!phone.trim()) errors.phone = 'Укажите телефон, на него перезвонит администратор'
  else if (!/^[\d\s()+-]+$/.test(phone)) errors.phone = 'В номере могут быть цифры, пробелы, скобки, «+» и «-»'
  else if (!/^(38)?0\d{9}$/.test(digits)) errors.phone = 'Нужен украинский номер: +380 и ещё девять цифр'

  return errors
}
