import { useRef } from 'react'
import Logo from './Logo.tsx'

const links = [
  { href: '#lab', text: 'Собрать машину' },
  { href: '#services', text: 'Работы и цены' },
  { href: '#report', text: 'Фотоотчёт' },
  { href: '#book', text: 'Записать машину' },
]

export default function Header() {
  const menu = useRef<HTMLElement>(null)

  return (
    <>
      <header className="head">
        <a className="home" href="#top" aria-label="Torque Lab, в начало"><Logo /><span>Torque Lab</span></a>
        <nav aria-label="Разделы">{links.map((l) => <a key={l.href} href={l.href}>{l.text}</a>)}</nav>
        <button className="burger" popoverTarget="menu">Меню</button>
      </header>
      <nav id="menu" ref={menu} popover="auto" aria-label="Меню" onClick={() => menu.current?.hidePopover()}>
        {links.map((l) => <a key={l.href} href={l.href}>{l.text}</a>)}
      </nav>
    </>
  )
}
