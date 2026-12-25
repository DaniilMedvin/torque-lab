import { useEffect, useRef, useState, type SubmitEvent } from 'react'
import { money, type Work } from '../data/works.ts'
import { total } from '../utils/estimate.ts'
import { validateRequest } from '../utils/validateRequest.ts'

const titles = ['Машина', 'Работы', 'Контакты']
const times = ['Утро, 8:00–12:00', 'День, 12:00–16:00', 'Вечер, 16:00–20:00']

interface Props {
  estimate: Work[]
  onDrop: (id: string) => void
}

export default function Booking({ estimate, onDrop }: Props) {
  const [step, setStep] = useState(0)
  const [car, setCar] = useState('')
  const [time, setTime] = useState(times[0])
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [checked, setChecked] = useState(false)
  const [accepted, setAccepted] = useState(false)
  const form = useRef<HTMLFormElement>(null)
  const moved = useRef(false)

  const errors = checked ? validateRequest(name, phone) : {}
  const noCar = checked && !car.trim()

  // После смены шага фокус идёт к первому полю, но не при загрузке страницы
  useEffect(() => {
    if (moved.current) form.current?.querySelector<HTMLElement>('.step input, .step h3')?.focus({ preventScroll: true })
  }, [step])

  function go(next: number) {
    moved.current = true
    setChecked(false)
    setAccepted(false)
    setStep(next)
  }

  function handleSubmit(event: SubmitEvent) {
    event.preventDefault()
    if (step === 0 && !car.trim()) {
      setChecked(true)
      form.current?.querySelector<HTMLElement>('[name=car]')?.focus()
      return
    }
    if (step < 2) return go(step + 1)
    const found = validateRequest(name, phone)
    setChecked(true)
    setAccepted(!found.name && !found.phone)
    const bad = found.name ? 'name' : found.phone ? 'phone' : null
    if (bad) form.current?.querySelector<HTMLElement>(`[name=${bad}]`)?.focus()
  }

  return (
    <section className="book" id="book">
      <div className="wrap">
        <div>
          <h2>Запишите машину</h2>
          <img src="img/car.webp" alt="Собранный спортивный универсал оранжевого цвета" width="1500" height="1000" loading="lazy" />
        </div>
        <form ref={form} noValidate onSubmit={handleSubmit}>
          <ol className="path">
            {titles.map((t, i) => <li key={t} aria-current={i === step ? 'step' : undefined} className={i <= step ? 'on' : undefined}>{t}</li>)}
          </ol>
          <div className="step" key={step}>
            {step === 0 && <>
              <label>
                Марка, модель и год
                <input name="car" maxLength={100} placeholder="Например, хэтчбек 2018 года" value={car} onChange={(e) => setCar(e.target.value)} aria-invalid={noCar} aria-describedby="car-error" />
                <span className="err" id="car-error">{noCar && 'Напишите, что за машина, хотя бы марку'}</span>
              </label>
              <fieldset>
                <legend>Когда удобно приехать</legend>
                {times.map((t) => <label key={t}><input type="radio" name="time" checked={t === time} onChange={() => setTime(t)} />{t}</label>)}
              </fieldset>
            </>}
            {step === 1 && <>
              <h3 tabIndex={-1}>{estimate.length ? 'Ваша смета' : 'В смете пока пусто'}</h3>
              {estimate.length
                ? <ul className="bill">
                    {estimate.map((w) => <li key={w.id}><span>{w.name}</span><b>{money(w.price)}</b><button type="button" aria-label={`Убрать: ${w.name}`} onClick={() => onDrop(w.id)}>Убрать</button></li>)}
                    <li className="sum"><span>Итого за работу</span><b>{money(total(estimate))}</b></li>
                  </ul>
                : <p>Ничего страшного. Приезжайте на&nbsp;диагностику за&nbsp;600&nbsp;₴, а&nbsp;работы выберем вместе. Или добавьте их <a href="#lab">в&nbsp;3D-сборке</a>.</p>}
            </>}
            {step === 2 && <>
              <label>
                Имя
                <input name="name" autoComplete="given-name" maxLength={100} value={name} onChange={(e) => { setName(e.target.value); setAccepted(false) }} aria-invalid={!!errors.name} aria-describedby="name-error" />
                <span className="err" id="name-error">{errors.name}</span>
              </label>
              <label>
                Телефон
                <input name="phone" type="tel" autoComplete="tel" maxLength={30} value={phone} onChange={(e) => { setPhone(e.target.value); setAccepted(false) }} aria-invalid={!!errors.phone} aria-describedby="phone-error" />
                <span className="err" id="phone-error">{errors.phone}</span>
              </label>
              <p>{car}. {time}. {estimate.length ? `Работы на ${money(total(estimate))}` : 'Диагностика, 600 ₴'}.</p>
            </>}
          </div>
          <div className="acts">
            <button className="btn">{step < 2 ? 'Дальше' : 'Записать машину'}</button>
            {step > 0 && <button type="button" className="btn dim" onClick={() => go(step - 1)}>Назад</button>}
          </div>
          <p className="done" role="status">{accepted && 'Всё заполнено верно. Это демо-сайт, поэтому запись никуда не отправлена.'}</p>
        </form>
      </div>
    </section>
  )
}
