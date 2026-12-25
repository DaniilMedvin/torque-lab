import { money, type Work } from '../data/works.ts'
import { plural, total } from '../utils/estimate.ts'

export default function EstimateBar({ estimate }: { estimate: Work[] }) {
  if (!estimate.length) return null
  return (
    <a className="bar" href="#book">
      <span>В смете {estimate.length} {plural(estimate.length, 'работа', 'работы', 'работ')}</span>
      <b key={total(estimate)}>{money(total(estimate))}</b>
      <span className="go">Записать машину</span>
    </a>
  )
}
