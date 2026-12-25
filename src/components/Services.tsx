import { extra, money, parts, type Work } from '../data/works.ts'

interface Props {
  estimate: Work[]
  onToggle: (work: Work) => void
}

export default function Services({ estimate, onToggle }: Props) {
  return (
    <section className="services wrap" id="services">
      <div className="intro">
        <h2>Работы и&nbsp;цены</h2>
        <p>Цена за&nbsp;работу, запчасти считаем отдельно и&nbsp;показываем чек. Нажмите на&nbsp;строку, и&nbsp;она попадёт в&nbsp;смету.</p>
      </div>
      <ul className="catalog">
        {parts.filter((p) => extra[p.id]).map((p) => (
          <li key={p.id}>
            <img src={`img/${p.id}.webp`} alt="" width="1200" height="900" loading="lazy" />
            <h3>{p.part}</h3>
            {[p, ...extra[p.id]].map((w) => {
              const inside = estimate.some((e) => e.id === w.id)
              return <button key={w.id} aria-pressed={inside} onClick={() => onToggle(w)}><span>{w.name}</span><b>{money(w.price)}</b></button>
            })}
          </li>
        ))}
      </ul>
    </section>
  )
}
