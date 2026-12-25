import { useEffect, useState } from 'react'

interface Shot {
  src: string
  how: string
}

const path = (name: string) => `img/stage/${name}.webp`

/** Чем новый кадр сменяет старый: полировка идёт по кругу, плёнка от носа к корме, остальное проявляется */
function change(from: string, to: string) {
  if (from === 'p-dull' && to === 'p-shine') return 'buff'
  if (from.startsWith('f-') && to.startsWith('f-')) return 'film'
  return to.startsWith('x-') ? 'fault' : 'fade'
}

/** Готовые кадры вместо живой 3D-сцены: для телефонов и браузеров без WebGL */
export default function Frames({ name, alt }: { name: string; alt: string }) {
  const [shots, setShots] = useState<Shot[]>([{ src: name, how: '' }])

  // старый кадр держим, пока новый не загрузится
  useEffect(() => {
    const next = new Image()
    next.onload = () => setShots((list) => {
      const last = list[list.length - 1]
      return last.src === name ? list : [last, { src: name, how: change(last.src, name) }]
    })
    next.src = path(name)
    return () => { next.onload = null }
  }, [name])

  return (
    <div className="frames3d" role="img" aria-label={alt}>
      {shots.map((s, i) => <img key={s.src} className={i ? s.how : undefined} src={path(s.src)} alt="" width="1000" height="800" loading={shots.length > 1 ? undefined : 'lazy'} />)}
    </div>
  )
}
