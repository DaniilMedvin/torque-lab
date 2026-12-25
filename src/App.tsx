import { useState } from 'react'
import Booking from './components/Booking.tsx'
import EstimateBar from './components/EstimateBar.tsx'
import Footer from './components/Footer.tsx'
import Header from './components/Header.tsx'
import Hero from './components/Hero.tsx'
import Lab from './components/Lab.tsx'
import Report from './components/Report.tsx'
import Services from './components/Services.tsx'
import type { Work } from './data/works.ts'

export default function App() {
  const [estimate, setEstimate] = useState<Work[]>([])
  // Плёнка одна на машину: новый выбор заменяет прежний, потому что id у них общий
  const put = (work: Work) => setEstimate((list) => [...list.filter((w) => w.id !== work.id), work])
  const drop = (id: string) => setEstimate((list) => list.filter((w) => w.id !== id))
  const toggle = (work: Work) => (estimate.some((w) => w.id === work.id && w.name === work.name) ? drop(work.id) : put(work))

  return (
    <>
      <a className="skip" href="#main">К содержанию</a>
      <Header />
      <main id="main">
        <Hero />
        <div>
          <Lab estimate={estimate} onToggle={toggle} />
          <Services estimate={estimate} onToggle={toggle} />
          <Report />
          <EstimateBar estimate={estimate} />
        </div>
        <Booking estimate={estimate} onDrop={drop} />
      </main>
      <Footer />
    </>
  )
}
