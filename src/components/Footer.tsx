import Logo from './Logo.tsx'

export default function Footer() {
  return (
    <footer className="foot wrap">
      <Logo />
      <p>Моторная улица, Запорожье<br />Ворота с&nbsp;оранжевой полосой</p>
      <p>Каждый день, 8:00–20:00<br /><a href="mailto:hello@torquelab.example">hello@torquelab.example</a></p>
      <p>Учебный проект: сервис, цены и&nbsp;отчёт вымышлены.</p>
    </footer>
  )
}
