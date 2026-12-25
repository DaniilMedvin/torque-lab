import { useEffect, useRef, useState } from 'react'
import { colors, finishes, money, parts, polish, symptoms, type Work } from '../data/works.ts'
import type { CarScene, View } from './carScene.ts'
import Frames from './Frames.tsx'

const modes = [
  { id: 'build', text: 'Сборка' },
  { id: 'faults', text: 'Диагностика' },
  { id: 'polish', text: 'Полировка' },
  { id: 'film', text: 'Плёнка' },
] as const
type Mode = (typeof modes)[number]['id']

const viewOf = (level: number): View => (level === 0 || level === parts.length ? 'car' : level === 1 ? 'spring' : 'wheel')
const rimLevel = parts.findIndex((p) => p.id === 'tire') + 1

// На телефоне вместо 3D готовые кадры: ни three.js, ни модель не грузятся
const PHONE = '(max-width: 640px), (max-height: 500px) and (pointer: coarse)'
const BUFF = 4200

interface Props {
  estimate: Work[]
  onToggle: (work: Work) => void
}

export default function Lab({ estimate, onToggle }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const scene = useRef<CarScene>(null)
  const [state, setState] = useState<'loading' | 'ready' | 'flat'>(() => (matchMedia(PHONE).matches ? 'flat' : 'loading'))
  const [mode, setMode] = useState<Mode>('build')
  const [level, setLevel] = useState(0)
  const [symptom, setSymptom] = useState<number | null>(null)
  const [shine, setShine] = useState<'dull' | 'busy' | 'done'>('dull')
  const [color, setColor] = useState(colors[0])
  const [finish, setFinish] = useState(finishes[0])

  // three.js и модель грузим, только когда до сцены почти долистали
  useEffect(() => {
    if (!canvas.current) return
    let gone = false
    let requested = false
    let inView = false
    const observer = new IntersectionObserver(async ([entry]) => {
      inView = entry.isIntersecting
      scene.current?.setVisible(inView)
      if (!inView || requested) return
      requested = true
      try {
        const { createCarScene } = await import('./carScene.ts')
        if (gone) return
        const created = await createCarScene(canvas.current!, (done) => setShine(done ? 'done' : 'dull'))
        if (gone) return created.dispose()
        scene.current = created
        created.setVisible(inView)
        setState('ready')
      } catch {
        if (!gone) setState('flat')
      }
    }, { rootMargin: '500px' })
    observer.observe(canvas.current)
    return () => {
      gone = true
      observer.disconnect()
      scene.current?.dispose()
      scene.current = null
    }
  }, [])

  function show(next: number, view = viewOf(next), fault: string | null = null) {
    setLevel(next)
    scene.current?.build(next, view)
    scene.current?.fault(fault)
  }

  function open(next: Mode) {
    setMode(next)
    setSymptom(null)
    if (next === 'build') show(level)
    if (next === 'faults') show(parts.length)
    if (next === 'polish') show(rimLevel, 'polish')
    if (next === 'film') show(parts.length)
  }

  function diagnose(i: number) {
    const { part } = symptoms[i]
    setSymptom(i)
    show(parts.findIndex((p) => p.id === part) + 1, undefined, part)
  }

  function wrap(nextColor: typeof color, nextFinish: typeof finish) {
    setColor(nextColor)
    setFinish(nextFinish)
    scene.current?.paint(nextColor.hex, nextFinish.id)
  }

  const polishing = estimate.some((w) => w.id === polish.id)
  function buff() {
    setShine('busy')
    if (!polishing) onToggle(polish)
    if (scene.current) scene.current.polish()
    else setTimeout(() => setShine('done'), matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : BUFF)
  }

  function scratch() {
    if (scene.current) scene.current.dull()
    else setShine('dull')
  }

  const add = (work: Work) => {
    const inside = estimate.some((w) => w.id === work.id && w.name === work.name)
    return <button className={inside ? 'add in' : 'add'} aria-pressed={inside} onClick={() => onToggle(work)}>{inside ? 'В смете' : 'Добавить в смету'}<b>{money(work.price)}</b></button>
  }
  const guilty = symptom === null ? null : parts.find((p) => p.id === symptoms[symptom].part)!

  const whole = `f-${color.id}-${finish.id}`
  let frame = whole
  if (mode === 'polish') frame = shine === 'dull' ? 'p-dull' : 'p-shine'
  else if (guilty) frame = `x-${guilty.id}`
  else if (mode === 'build' && level < parts.length) frame = `b${level}`
  const caption = mode === 'polish' ? (shine === 'dull' ? 'Колёсный диск в царапинах и пыли' : 'Отполированный колёсный диск')
    : guilty ? `На машине подсвечена деталь: ${guilty.part}`
      : frame !== whole ? (level ? `Шасси, последняя надетая деталь: ${parts[level - 1].part}` : 'Голое шасси с двигателем')
        : `Универсал, цвет: ${color.name}, ${finish.name}`

  return (
    <section className="lab" id="lab">
      <div className="wrap intro">
        <h2>Соберите машину сами</h2>
        <p>Нажимайте на&nbsp;детали: они встают на&nbsp;шасси слой за&nbsp;слоем. У&nbsp;каждой написано, зачем она нужна и&nbsp;сколько стоит ремонт.</p>
      </div>
      <div className="modes wrap" role="group" aria-label="Режим сцены">
        {modes.map((m) => <button key={m.id} aria-pressed={mode === m.id} onClick={() => open(m.id)}>{m.text}</button>)}
      </div>
      <div className="bench wrap">
        <div className="stage">
          {state === 'flat'
            ? <Frames name={frame} alt={caption} />
            : <canvas ref={canvas} role="img" aria-label="Трёхмерная машина, её можно вращать" />}
          {state === 'loading' && <p className="wait">Выкатываем шасси…</p>}
          {state === 'ready' && <p className="hint">Потяните, чтобы повернуть</p>}
        </div>

        <div className="panel" key={mode}>
          {mode === 'build' && <>
            <ol className="rows">
              {parts.map((p, i) => (
                <li key={p.id} className={i < level ? 'on' : undefined}>
                  <button aria-expanded={level === i + 1} onClick={() => show(level === i + 1 ? i : i + 1)}><span>{p.part}</span><b>{money(p.price)}</b></button>
                  {level === i + 1 && <div className="more"><p>{p.what}</p><p>{p.wear}</p>{add(p)}</div>}
                </li>
              ))}
            </ol>
            <div className="acts">
              <button className="btn" disabled={level === parts.length} onClick={() => show(parts.length)}>Собрать всё</button>
              <button className="btn dim" disabled={level === 0} onClick={() => show(0)}>Разобрать</button>
            </div>
          </>}

          {mode === 'faults' && <>
            <h3>Что не так с&nbsp;машиной?</h3>
            <ul className="rows">
              {symptoms.map((s, i) => (
                <li key={s.text} className={symptom === i ? 'on' : undefined}>
                  <button aria-expanded={symptom === i} onClick={() => diagnose(i)}><span>{s.text}</span></button>
                  {symptom === i && <div className="more"><p><strong>{guilty!.part}.</strong> {s.why}</p>{add(guilty!)}</div>}
                </li>
              ))}
            </ul>
            <p className="note">Это подсказка, а&nbsp;не&nbsp;диагноз. Точную причину найдём на&nbsp;подъёмнике.</p>
          </>}

          {mode === 'polish' && <>
            <h3>Полировка дисков</h3>
            <p>Диск помутнел от&nbsp;тормозной пыли и&nbsp;щёток на&nbsp;мойке. Снимаем верхний слой тремя пастами, от&nbsp;грубой к&nbsp;тонкой, потом закрываем керамикой.</p>
            <p>Комплект занимает шесть часов. Блеск держится около года.</p>
            {shine === 'done'
              ? <>{add(polish)}<button className="btn dim" onClick={scratch}>Вернуть царапины</button></>
              : <button className="add in" disabled={shine === 'busy' || state === 'loading'} onClick={buff}>{shine === 'busy' ? 'Полируем…' : polishing ? 'Отполировать' : 'Отполировать и в смету'}<b>{money(polish.price)}</b></button>}
          </>}

          {mode === 'film' && <>
            <h3>Цвет</h3>
            <div className="swatches">
              {colors.map((c) => <button key={c.id} aria-pressed={c === color} onClick={() => wrap(c, finish)}><i style={{ background: c.hex }} />{c.name}</button>)}
            </div>
            <h3>Поверхность</h3>
            <div className="finishes">
              {finishes.map((f) => <button key={f.id} aria-pressed={f === finish} onClick={() => wrap(color, f)}>{f.name}</button>)}
            </div>
            <p>{finish.text}</p>
            {add({ id: 'film', name: `Плёнка: ${finish.name.toLowerCase()}, ${color.name.toLowerCase()}`, price: finish.price })}
          </>}
        </div>
      </div>
    </section>
  )
}
