import { useState } from 'react'

const steps = [
  { img: 'r-wash', name: 'Приёмка', time: '9:10', alt: 'Мойка тёмной машины с пеной', text: 'Моем и снимаем кузов со всех сторон. Каждая царапина на фото с датой, спорить потом не о чем.' },
  { img: 'r-check', name: 'Диагностика', time: '10:05', alt: 'Механик работает с двигателем', text: 'Фото каждой изношенной детали рядом с новой. Вы решаете, что менять сейчас, а что подождёт.' },
  { img: 'r-repair', name: 'Ремонт', time: '12:40', alt: 'Рука мастера с ключом над двигателем', text: 'Снимаем узел до, во время и после. Старые запчасти складываем в коробку и отдаём вам.' },
  { img: 'before', name: 'Диски', time: '15:20', alt: 'Матовый поцарапанный колёсный диск', text: 'Один ракурс, один свет. Нажмите «После», чтобы увидеть диск после полировки.' },
  { img: 'r-film', name: 'Плёнка', time: '17:00', alt: 'Мастер прижимает плёнку к кузову у фары', text: 'Показываем стыки и подвороты крупно, потому что именно там плёнка отходит первой.' },
  { img: 'r-done', name: 'Выдача', time: '19:30', alt: 'Чистая машина в тёмном боксе', text: 'Последние кадры, пробег и гарантия на работу. Ссылка на отчёт остаётся у вас.' },
]

export default function Report() {
  const [step, setStep] = useState(0)
  const [after, setAfter] = useState(false)
  const [under, setUnder] = useState('r-wash')
  const current = steps[step]
  const disc = current.img === 'before'
  const shown = disc && after ? 'after' : current.img

  // Прежний кадр остаётся снизу, новый открывается поверх него
  function change(nextStep: number, nextAfter = false) {
    setUnder(shown)
    setStep(nextStep)
    setAfter(nextAfter)
  }

  return (
    <section className="report wrap" id="report">
      <div className="intro">
        <h2>День машины в&nbsp;фотографиях</h2>
        <p>Отчёт приходит в&nbsp;мессенджер по&nbsp;ходу работы. Вот так выглядит один день, нажмите на&nbsp;этап.</p>
      </div>
      <div className="frames">
        <div className="shot">
          <img src={`img/${under}.webp`} alt="" width="1500" height="1000" loading="lazy" />
          <img key={shown} className="new" src={`img/${shown}.webp`} alt={shown === 'after' ? 'Тот же диск после полировки, зеркальный' : current.alt} width="1500" height="1000" loading="lazy" />
          {disc && <div className="toggle">
            <button aria-pressed={!after} onClick={() => after && change(step)}>До</button>
            <button aria-pressed={after} onClick={() => !after && change(step, true)}>После</button>
          </div>}
        </div>
        <ol className="rows">
          {steps.map((s, i) => (
            <li key={s.name} className={i === step ? 'on' : undefined}>
              <button aria-expanded={i === step} onClick={() => i !== step && change(i)}><span>{s.name}</span><time>{s.time}</time></button>
              {i === step && <div className="more"><p>{s.text}</p></div>}
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}
