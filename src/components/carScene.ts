import {
  ACESFilmicToneMapping, CanvasTexture, CapsuleGeometry, Color, CylinderGeometry, DirectionalLight, DoubleSide, Group, Mesh, MeshBasicMaterial,
  MeshPhysicalMaterial, MeshStandardMaterial, PerspectiveCamera, PlaneGeometry, PMREMGenerator, Scene, Vector3, WebGLRenderer,
  type IUniform, type Material,
} from 'three'
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'

const ORDER = ['suspension', 'hub', 'disc', 'caliper', 'rim', 'tire', 'body']
const FLY = 0.85
const STAGGER = 0.28
const POLISH = 4.2
const PAINT = 1.5
const FINISH: Record<string, [roughness: number, clearcoat: number, metalness: number]> = { gloss: [0.24, 1, 0.45], satin: [0.4, 0.15, 0.6], matte: [0.72, 0, 0.3] }
/** Куда смотрит камера: цель, расстояние, поворот и наклон */
const VIEWS = {
  car: { at: [0, 0.44, 0], far: 5.6, yaw: 0.72, pitch: 0.24 },
  wheel: { at: [1.3, 0.34, 0.74], far: 2.25, yaw: 0.5, pitch: 0.16 },
  spring: { at: [1.3, 0.46, 0.6], far: 2.7, yaw: 0.78, pitch: 0.32 },
  polish: { at: [1.3, 0.33, 0.8], far: 1.75, yaw: 0.26, pitch: 0.06 },
} as const
export type View = keyof typeof VIEWS

const clamp = (v: number) => Math.min(1, Math.max(0, v))
const out = (v: number) => 1 - (1 - clamp(v)) ** 4
const NOISE = `
  float hash(vec3 p){ p = fract(p * .3183 + .1); p *= 17.; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
  float noise(vec3 x){ vec3 i = floor(x), f = fract(x); f = f * f * (3. - 2. * f);
    return mix(mix(mix(hash(i), hash(i + vec3(1,0,0)), f.x), mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y),
               mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x), mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y), f.z); }`

/** Дописывает в стандартный материал свой цвет, шероховатость и свечение, зависящие от точки детали */
function patch(material: MeshStandardMaterial, uniforms: Record<string, IUniform>, head: string, color: string, rough: string, glow: string) {
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms)
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vPos;').replace('#include <begin_vertex>', 'vPos = position;\n#include <begin_vertex>')
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vPos;\n${head}`)
      .replace('#include <color_fragment>', color)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>\n${rough}`)
      .replace('#include <emissivemap_fragment>', glow)
  }
  material.customProgramCacheKey = () => head
}

function studio(renderer: WebGLRenderer) {
  const room = new Scene()
  room.background = new Color(0x060708)
  // Лампы гаснут к краям, иначе в кузове отражаются прямоугольники
  const soft = document.createElement('canvas')
  soft.width = soft.height = 128
  const ink = soft.getContext('2d')!
  const pixels = ink.createImageData(128, 128)
  const rise = (v: number) => { const t = Math.min(1, Math.min(v, 127 - v) / 44); return t * t * (3 - 2 * t) }
  for (let i = 0; i < 128 * 128; i++) pixels.data.set([255, 255, 255, 255 * rise(i % 128) * rise(i >> 7)], i * 4)
  ink.putImageData(pixels, 0, 0)
  const map = new CanvasTexture(soft)
  const lamp = (color: number, power: number, size: [number, number], at: [number, number, number]) => {
    const mesh = new Mesh(new PlaneGeometry(...size), new MeshBasicMaterial({ color: new Color(color).multiplyScalar(power), map, transparent: true, depthWrite: false, side: DoubleSide }))
    mesh.position.set(...at)
    mesh.lookAt(0, 0, 0)
    room.add(mesh)
  }
  lamp(0xffffff, 9, [11, 2.2], [0, 5, 0.5])
  lamp(0xdfe9ff, 6, [11, 1.4], [0, 2.2, 6])
  lamp(0xaab4c0, 0.9, [20, 9], [0, 2.5, 9])
  lamp(0xffffff, 5, [2.4, 5], [6, 1.6, 2])
  lamp(0xff6a2a, 4, [2, 5], [-6, 1.6, 1])
  lamp(0xdfe9ff, 4, [11, 1.4], [0, 2.6, -6])
  const pmrem = new PMREMGenerator(renderer)
  const target = pmrem.fromScene(room, 0.01, 0.1, 100, { size: 512 })
  pmrem.dispose()
  map.dispose()
  room.traverse((o) => { if (o instanceof Mesh) { o.geometry.dispose(); o.material.dispose() } })
  return target
}

export interface CarScene {
  /** Сколько слоёв надето, какая деталь выбрана и откуда смотреть */
  build: (level: number, view: View) => void
  /** Подсветить виновную деталь или снять подсветку */
  fault: (part: string | null) => void
  polish: () => void
  dull: () => void
  paint: (color: string, finish: string) => void
  setVisible: (visible: boolean) => void
  dispose: () => void
}

export async function createCarScene(canvas: HTMLCanvasElement, onPolish: (done: boolean) => void): Promise<CarScene> {
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches
  const renderer = new WebGLRenderer({ canvas, antialias: true, alpha: true })
  const draco = new DRACOLoader().setDecoderPath('draco/')
  const gltf = await new GLTFLoader().setDRACOLoader(draco).loadAsync('car.glb').catch((error) => { renderer.dispose(); throw error }).finally(() => draco.dispose())
  renderer.toneMapping = ACESFilmicToneMapping
  const scene = new Scene()
  const environment = studio(renderer)
  scene.environment = environment.texture
  const key = new DirectionalLight(0xffffff, 1.2)
  key.position.set(3, 6, 5)
  scene.add(key)
  const camera = new PerspectiveCamera(32, 1, 0.05, 40)

  const rimUniforms = { uPolish: { value: 0 }, uEdge: { value: 0 } }
  const paintUniforms = {
    uSweep: { value: 1 }, uOld: { value: new Color('#33383d') }, uNew: { value: new Color('#33383d') }, uOldRough: { value: 0.24 }, uNewRough: { value: 0.24 },
  }

  // У каждой детали свои копии материалов, чтобы подсвечивать её отдельно
  const materials: Record<string, MeshStandardMaterial[]> = {}
  function dress(name: string) {
    const node = gltf.scene.getObjectByName(name)!
    const own = new Map<string, MeshStandardMaterial>()
    node.traverse((mesh) => {
      if (!(mesh instanceof Mesh)) return
      const source = mesh.material as MeshStandardMaterial
      let material = own.get(source.name)
      if (!material) {
        material = source.clone()
        if (source.name === 'lamp' || source.name === 'tail') material.emissive.copy(source.color).multiplyScalar(1.6)
        if (name === 'rim' && source.name === 'alu') patch(material, rimUniforms, `uniform float uPolish, uEdge;${NOISE}`, `
          float turn = fract(atan(vPos.x, vPos.y) / 6.28318 + 1.);
          float clean = uPolish >= 1. ? 1. : 1. - smoothstep(uPolish - .035, uPolish + .005, turn);
          float dirt = noise(vPos * 34.) * .6 + noise(vPos * 90.) * .4;
          float scratch = smoothstep(.66, .72, noise(vec3(vPos.x * 260. + vPos.y * 190., vPos.y * 26. - vPos.x * 34., 2.)));
          diffuseColor.rgb = mix(mix(vec3(.13, .13, .135), vec3(.27, .27, .275), dirt) + scratch * .1, vec3(.86, .87, .89), clean);`,
        'roughnessFactor = mix(.62 + dirt * .25, .09, clean);',
        `float edge = uEdge * smoothstep(.05, 0., abs(turn - uPolish + .015));\ntotalEmissiveRadiance += vec3(1., .42, .12) * edge * .55;`)
        // порошковая краска рамы и литьё: мелкое зерно, вдали гаснет, чтобы не рябило
        if (source.name === 'frame' || source.name === 'cast') {
          const [tone, depth] = source.name === 'cast' ? ['1.', '.09'] : ['1.6', '.03']
          patch(material, {}, `${NOISE}\n#define GRAIN 420.\n#define TONE ${tone}\n#define DEPTH ${depth}`, `
            float grain = noise(vPos * GRAIN), near = 1. - smoothstep(.3, 1.1, length(fwidth(vPos)) * GRAIN);
            float wear = noise(vPos * 24.) * .5 + noise(vPos * 70.) * .5;
            diffuseColor.rgb *= TONE * (.92 + wear * .16);`,
          'roughnessFactor += (wear - .5) * .1 + (grain - .5) * .16 * near;',
          `vec3 px = dFdx(-vViewPosition), py = dFdy(-vViewPosition), rx = cross(py, normal), ry = cross(normal, px);
          float area = dot(px, rx);
          normal = normalize(abs(area) * normal - sign(area) * (dFdx(grain) * rx + dFdy(grain) * ry) * near * DEPTH / GRAIN);`)
        }
        if (source.name === 'paint') {
          material = new MeshPhysicalMaterial({ metalness: 0.45, roughness: 0.24, clearcoat: 1, clearcoatRoughness: 0.05 })
          patch(material, paintUniforms, 'uniform float uSweep, uOldRough, uNewRough; uniform vec3 uOld, uNew;', `
            float front = mix(2.6, -2.6, uSweep) + vPos.y * .35;
            float fresh = smoothstep(front - .02, front + .02, vPos.x);
            diffuseColor.rgb = mix(uOld, uNew, fresh);`,
          'roughnessFactor = mix(uOldRough, uNewRough, fresh);',
          'totalEmissiveRadiance += vec3(1., .5, .25) * smoothstep(.07, 0., abs(vPos.x - front)) * step(.001, uSweep) * step(uSweep, .999) * .8;')
        }
        own.set(source.name, material)
      }
      mesh.material = material
    })
    materials[name] = [...own.values()]
    return node
  }

  scene.add(dress('chassis'))
  const corners = [[1.3, 1], [1.3, -1], [-1.3, 1], [-1.3, -1]].map(([x, side]) => {
    const corner = new Group()
    corner.position.set(x, 0.33, side * 0.78)
    // в модели колесо смотрит наружу в сторону -Z
    corner.rotation.y = side > 0 ? Math.PI : 0
    scene.add(corner)
    return corner
  })
  const nodes = ORDER.map((name) => {
    const node = dress(name)
    if (name === 'body') { scene.add(node); return [node] }
    return corners.map((corner) => { const copy = node.clone(); corner.add(copy); return copy })
  })
  const paint = materials.body.find((m) => m instanceof MeshPhysicalMaterial) as MeshPhysicalMaterial
  const base = Object.fromEntries(Object.entries(materials).map(([name, list]) => [name, list.map((m) => m.emissive.clone())]))

  // Тень под машиной и полировальная машинка
  const blot = document.createElement('canvas')
  blot.width = blot.height = 128
  const ink = blot.getContext('2d')!
  const fade = ink.createRadialGradient(64, 64, 8, 64, 64, 64)
  fade.addColorStop(0, 'rgba(0,0,0,.85)')
  fade.addColorStop(1, 'rgba(0,0,0,0)')
  ink.fillStyle = fade
  ink.fillRect(0, 0, 128, 128)
  const shadow = new Mesh(new PlaneGeometry(6.4, 3.4), new MeshBasicMaterial({ map: new CanvasTexture(blot), transparent: true, depthWrite: false }))
  shadow.rotation.x = -Math.PI / 2
  scene.add(shadow)

  const tool = new Group()
  const pad = new Mesh(new CylinderGeometry(0.062, 0.068, 0.03, 40), new MeshStandardMaterial({ color: 0xff5a1f, roughness: 0.95 }))
  const plate = new Mesh(new CylinderGeometry(0.05, 0.06, 0.014, 40), new MeshStandardMaterial({ color: 0x111214, roughness: 0.4 }))
  const motor = new Mesh(new CylinderGeometry(0.03, 0.036, 0.13, 28), new MeshStandardMaterial({ color: 0x2a2d31, roughness: 0.4, metalness: 0.4 }))
  const grip = new Mesh(new CapsuleGeometry(0.02, 0.2, 6, 18), new MeshStandardMaterial({ color: 0x3a3e43, roughness: 0.5 }))
  for (const m of [pad, plate, motor]) m.rotation.x = Math.PI / 2
  plate.position.z = 0.022
  motor.position.z = 0.09
  grip.position.set(0.1, 0.07, 0.13)
  grip.rotation.z = -0.96
  tool.add(pad, plate, motor, grip)
  tool.visible = false
  scene.add(tool)

  // --- Состояние анимации ---
  const progress = ORDER.map(() => 0)
  const goal = ORDER.map(() => ({ on: false, from: 0, start: 0 }))
  const flash = ORDER.map(() => 0)
  let faulty: string | null = null
  let polishStart = 0
  let paintStart = 0
  let view: View = 'car'
  let dragYaw = 0
  let dragPitch = 0
  const eye = { at: new Vector3(...VIEWS.car.at), far: 8, yaw: VIEWS.car.yaw - 0.5, pitch: VIEWS.car.pitch }
  let aspect = 1.5
  let frame = 0
  let last = 0
  let visible = false
  let dragging = false
  const pointer = { x: 0, y: 0 }

  function place(i: number) {
    const p = progress[i]
    const rest = 1 - out(p)
    for (const [k, node] of nodes[i].entries()) {
      node.visible = p > 0
      const name = ORDER[i]
      if (name === 'body') node.position.y = rest * 1.9
      else if (name === 'suspension') node.position.y = rest * (0.9 + k * 0.05)
      else {
        node.position.z = -rest * (1.1 + k * 0.06)
        if (name !== 'caliper') node.rotation.z = rest * 3.2
      }
      node.scale.setScalar(Math.min(1, 0.2 + p * 3))
    }
  }

  function light(now: number) {
    ORDER.forEach((name, i) => {
      const pulse = faulty === name ? 0.24 + 0.15 * Math.sin(now / 190) * (calm ? 0 : 1) : flash[i] * (name === 'body' ? 0.04 : 0.14)
      materials[name].forEach((m, k) => m.emissive.copy(base[name][k]).lerp(ORANGE, clamp(pulse)))
    })
    const dim = (name: string) => (faulty && faulty !== name ? 0.3 : 1)
    for (const name in materials) for (const m of materials[name]) m.envMapIntensity += (dim(name) - m.envMapIntensity) * 0.12
  }

  function polishing(now: number) {
    if (!polishStart) return
    const t = calm ? 9 : (now - polishStart) / 1000 - 0.7
    const p = clamp(t / POLISH)
    rimUniforms.uPolish.value = p
    rimUniforms.uEdge.value = p > 0 && p < 1 ? 1 : 0
    tool.visible = t < POLISH + 0.5
    const angle = p * Math.PI * 2
    const reach = 0.135 + Math.sin(t * 9) * 0.04
    const away = (1 - out((t + 0.7) / 0.7)) + clamp((t - POLISH) / 0.5) ** 2
    // тот же отсчёт угла, что в шейдере диска, но в координатах сцены
    tool.position.set(1.3 - Math.sin(angle) * reach + away * 0.5, 0.33 + Math.cos(angle) * reach + away * 0.2, 0.89 + away * 0.8)
    pad.rotation.y = now / 25
    if (t >= POLISH + 0.5) { polishStart = 0; tool.visible = false; onPolish(true) }
  }

  function render(now: number) {
    frame = visible ? requestAnimationFrame(render) : 0
    const dt = Math.min(0.05, (now - last) / 1000)
    last = now
    goal.forEach((g, i) => {
      const t = calm ? 1 : clamp((now - g.start) / 1000 / FLY)
      const before = progress[i]
      progress[i] = g.on ? g.from + (1 - g.from) * t : g.from * (1 - t)
      if (before < 0.55 && progress[i] >= 0.55 && g.on) flash[i] = 1
      flash[i] = Math.max(0, flash[i] - dt * 1.4)
      place(i)
    })
    if (paintStart) {
      const t = calm ? 1 : clamp((now - paintStart) / 1000 / PAINT)
      paintUniforms.uSweep.value = t
      if (t === 1) paintStart = 0
    }
    polishing(now)
    light(now)

    const v = VIEWS[view]
    const k = calm ? 1 : 1 - Math.exp(-dt * 4.2)
    eye.at.lerp(point.set(v.at[0], v.at[1], v.at[2]), k)
    eye.far += (v.far * Math.max(1, 1.45 / aspect) - eye.far) * k
    const sway = calm || dragging || view === 'polish' ? 0 : Math.sin(now / 3200) * 0.08
    eye.yaw += (v.yaw + dragYaw + sway - eye.yaw) * k
    eye.pitch += (v.pitch + dragPitch - eye.pitch) * k
    camera.position.set(Math.sin(eye.yaw) * Math.cos(eye.pitch), Math.sin(eye.pitch), Math.cos(eye.yaw) * Math.cos(eye.pitch)).multiplyScalar(eye.far).add(eye.at)
    camera.lookAt(eye.at)
    renderer.render(scene, camera)
  }
  const point = new Vector3()

  const resize = new ResizeObserver(() => {
    const { clientWidth: w, clientHeight: h } = canvas
    if (!w || !h) return
    renderer.setPixelRatio(Math.min(Math.max(devicePixelRatio, 1.5), 2))
    renderer.setSize(w, h, false)
    camera.aspect = aspect = w / h
    camera.updateProjectionMatrix()
    if (!visible) renderer.render(scene, camera)
  })
  resize.observe(canvas)

  const abort = new AbortController()
  const on = (type: 'pointerdown' | 'pointermove' | 'pointerup' | 'pointercancel', fn: (e: PointerEvent) => void) => canvas.addEventListener(type, fn, { signal: abort.signal })
  on('pointerdown', (e) => { dragging = true; pointer.x = e.clientX; pointer.y = e.clientY; canvas.setPointerCapture(e.pointerId) })
  on('pointermove', (e) => {
    if (!dragging) return
    dragYaw -= (e.clientX - pointer.x) * 0.008
    dragPitch = Math.min(0.9, Math.max(-0.12, dragPitch + (e.clientY - pointer.y) * 0.005))
    pointer.x = e.clientX
    pointer.y = e.clientY
  })
  on('pointerup', () => { dragging = false })
  on('pointercancel', () => { dragging = false })

  return {
    build(level, nextView) {
      const now = performance.now()
      const adding = goal.map((g, i) => i < level && !g.on)
      let queue = 0
      goal.forEach((g, i) => {
        const wanted = i < level
        if (g.on === wanted) return
        goal[i] = { on: wanted, from: progress[i], start: now }
        // снимаем снаружи внутрь, надеваем изнутри наружу
        if (adding[i]) goal[i].start = now + 1000 * STAGGER * queue++
      })
      let leaving = 0
      for (let i = ORDER.length - 1; i >= level; i--) if (goal[i].start === now) goal[i].start = now + 120 * leaving++
      if (view !== nextView) { dragYaw = dragPitch = 0 }
      view = nextView
    },
    fault(part) { faulty = part },
    polish() { rimUniforms.uPolish.value = 0; polishStart = performance.now() },
    dull() { polishStart = 0; tool.visible = false; rimUniforms.uPolish.value = rimUniforms.uEdge.value = 0; onPolish(false) },
    paint(color, finish) {
      const u = paintUniforms
      u.uOld.value.copy(u.uNew.value)
      u.uOldRough.value = u.uNewRough.value
      u.uNew.value.set(color)
      const [roughness, clearcoat, metalness] = FINISH[finish]
      u.uNewRough.value = roughness
      Object.assign(paint, { clearcoat, metalness })
      u.uSweep.value = 0
      paintStart = performance.now()
    },
    setVisible(next) {
      visible = next
      if (next && !frame) { last = performance.now(); frame = requestAnimationFrame(render) }
    },
    dispose() {
      visible = false
      cancelAnimationFrame(frame)
      resize.disconnect()
      abort.abort()
      scene.traverse((o) => {
        if (!(o instanceof Mesh)) return
        o.geometry.dispose()
        ;(o.material as Material).dispose()
      })
      shadow.material.map!.dispose()
      environment.dispose()
      renderer.dispose()
    },
  }
}

const ORANGE = new Color(0xff7a2a)
