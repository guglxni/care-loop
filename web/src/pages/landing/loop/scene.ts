import {
  CapsuleGeometry,
  Color,
  DirectionalLight,
  Group,
  HemisphereLight,
  InstancedMesh,
  Matrix4,
  Mesh,
  MeshStandardMaterial,
  PerspectiveCamera,
  Plane,
  PointLight,
  Raycaster,
  Scene,
  SphereGeometry,
  Vector2,
  Vector3,
  WebGLRenderer,
} from "three"
import { BAR_RADIUS, BARS, HALF_VIEW, PART_ANGLE, RADIUS, type RingPart } from "./ring"

/*
 *    0 ms   the ring faces the reader: the logo, drawn as points
 *  250 ms   it tips back and the points grow into bars
 * 1500 ms   the call speaks: a wave runs through the reported bars
 * 4000 ms   everything rests and drawing stops
 *
 * After that it draws only while something is changing.
 */
const TIMING = { hold: 0.25, tip: 1.25, voice: 2.6, sweep: 3.2 }
const TILT = 1.02
const DISTANCE = 11
/** Tipped back, the ring is shallower, so it can be shown larger. */
const CLOSER = 1.34
const PARTS: RingPart[] = ["measured", "reported", "unconfirmed"]

export type RingColors = Record<RingPart | "background", string>

export type LoopScene = {
  focus: (part: RingPart | null) => void
  /** Sends a wave through the reported bars. */
  speak: () => void
  dispose: () => void
}

type Options = {
  colors: RingColors
  /** Reduced motion: draw the finished ring, and jump between states. */
  still: boolean
  onReady: () => void
  onLost: () => void
}

const easeOut = (t: number) => 1 - (1 - t) ** 3
const wrap = (angle: number) => Math.atan2(Math.sin(angle), Math.cos(angle))

/** Throws when WebGL is not available. */
export function createLoopScene(canvas: HTMLCanvasElement, { colors, still, onReady, onLost }: Options): LoopScene {
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "low-power" })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))

  const scene = new Scene()
  const camera = new PerspectiveCamera((2 * Math.atan(HALF_VIEW / DISTANCE) * 180) / Math.PI, 1, 1, 30)
  camera.position.z = DISTANCE

  const key = new DirectionalLight(0xffffff, 2)
  key.position.set(-2, 3, 8)
  scene.add(new HemisphereLight(0xffffff, 0x9fb5ac, 1.9), key)

  const tilt = new Group()
  const ring = new Group()
  tilt.add(ring)
  scene.add(tilt)

  const barGeometry = new CapsuleGeometry(BAR_RADIUS, 1, 5, 10).rotateX(Math.PI / 2)
  const barMaterial = new MeshStandardMaterial({ roughness: 0.55 })
  const bars = new InstancedMesh(barGeometry, barMaterial, BARS.length)
  bars.frustumCulled = false
  ring.add(bars)

  const beadGeometry = new SphereGeometry(0.17, 32, 24)
  const beadMaterial = new MeshStandardMaterial({
    color: colors.unconfirmed,
    emissive: colors.unconfirmed,
    roughness: 0.6,
  })
  const bead = new Mesh(beadGeometry, beadMaterial)
  const glow = new PointLight(colors.unconfirmed, 0, 2)
  ring.add(bead, glow)

  const partColor = {
    measured: new Color(colors.measured),
    reported: new Color(colors.reported),
    unconfirmed: new Color(colors.unconfirmed),
  }
  const background = new Color(colors.background)

  const heights = BARS.map(() => 0)
  const ripples = BARS.map(() => 0)
  const strength: Record<RingPart, number> = { measured: 1, reported: 1, unconfirmed: 1 }
  const pointer = new Vector2()
  const lean = new Vector2()
  let focused: RingPart | null = null
  let age = still ? Infinity : 0
  let time = 0
  let voice = 0
  let sweep = 0
  let spoke = still
  let spin = 0
  let gapFill = 0

  const matrix = new Matrix4()
  const color = new Color()

  /** Moves everything towards its target. Returns the largest change left to make. */
  function advance(dt: number): number {
    age += dt
    time += Number.isFinite(dt) ? dt : 0
    let left = 0
    const approach = (from: number, to: number, rate: number) => {
      const next = to + (from - to) * Math.exp(-rate * dt)
      left = Math.max(left, Math.abs(to - next))
      return next
    }

    const opened = easeOut(Math.min(1, Math.max(0, (age - TIMING.hold) / TIMING.tip)))
    if (opened < 1) left = 1
    if (opened === 1 && !spoke) {
      spoke = true
      voice = 1
    }
    voice = Math.max(0, voice - dt / TIMING.voice)
    sweep = Math.max(0, sweep - dt / TIMING.sweep)
    if (voice > 0 || sweep > 0) left = 1

    // Turn the chosen part to the front, the short way round. At rest the opening sits front right.
    const facing = focused ? -Math.PI / 2 - PART_ANGLE[focused] : -0.75 * opened
    const target = spin + wrap(facing - spin)
    spin = approach(spin, target, 3.2)
    ring.rotation.z = spin

    lean.x = approach(lean.x, pointer.x, 4)
    lean.y = approach(lean.y, pointer.y, 4)
    tilt.rotation.x = -(TILT + lean.y * 0.14) * opened
    tilt.rotation.y = lean.x * 0.16 * opened

    const zoom = 1 + (CLOSER - 1) * opened
    if (camera.zoom !== zoom) {
      camera.zoom = zoom
      camera.updateProjectionMatrix()
    }

    for (const part of PARTS) strength[part] = approach(strength[part], focused && focused !== part ? 0.32 : 1, 6)
    gapFill = approach(gapFill, focused === "unconfirmed" ? 1 : 0, 5)

    BARS.forEach((bar, i) => {
      ripples[i] = approach(ripples[i], 0, 2.4)
      const lift = 0.55 + 0.45 * strength[bar.part]
      let height = (bar.height * lift + ripples[i]) * opened
      if (bar.part === "reported") {
        height += voice * bar.height * 0.7 * Math.sin(time * 11 - i * 0.55)
      } else if (bar.part === "unconfirmed") {
        height += gapFill * 0.3
      }
      heights[i] = approach(heights[i], Math.max(0, height), 14)
      matrix.makeScale(1, 1, (heights[i] + 2 * BAR_RADIUS) / (1 + 2 * BAR_RADIUS))
      matrix.setPosition(Math.cos(bar.angle) * RADIUS, Math.sin(bar.angle) * RADIUS, 0)
      bars.setMatrixAt(i, matrix)

      const shown = bar.part === "unconfirmed" ? 0.35 + 0.65 * gapFill : 1
      color.copy(background).lerp(partColor[bar.part], strength[bar.part] * shown)
      bars.setColorAt(i, color)
    })
    bars.instanceMatrix.needsUpdate = true
    if (bars.instanceColor) bars.instanceColor.needsUpdate = true

    // The open point looks for its place in the gap, then waits in the middle.
    const beadAngle = Math.sin(time * 3.4) * 0.42 * sweep
    bead.position.set(Math.cos(beadAngle) * RADIUS, Math.sin(beadAngle) * RADIUS, 0.3 * gapFill)
    bead.scale.setScalar(1 + 0.35 * gapFill)
    beadMaterial.emissiveIntensity = 0.12 * strength.unconfirmed
    glow.position.copy(bead.position)
    glow.intensity = 1.5 * strength.unconfirmed + 2 * gapFill
    return left
  }

  let frame = 0
  let previous = 0
  let visible = false
  let sized = false
  let ready = false

  function draw() {
    renderer.render(scene, camera)
    if (!ready) {
      ready = true
      onReady()
    }
  }

  function tick(now: number) {
    frame = 0
    const dt = previous ? Math.min(0.05, (now - previous) / 1000) : 1 / 60
    previous = now
    const left = advance(dt)
    draw()
    if (left > 0.002) wake()
    else previous = 0
  }

  function wake() {
    if (!visible || !sized) return
    if (still) {
      advance(Infinity)
      draw()
    } else if (!frame) {
      frame = requestAnimationFrame(tick)
    }
  }

  const resizing = new ResizeObserver(([entry]) => {
    const { width, height } = entry.contentRect
    if (!width || !height) return
    renderer.setSize(width, height, false)
    camera.aspect = width / height
    camera.updateProjectionMatrix()
    sized = true
    wake()
  })
  const watching = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting
    if (visible) {
      wake()
    } else {
      cancelAnimationFrame(frame)
      frame = 0
      previous = 0
    }
  })
  resizing.observe(canvas)
  watching.observe(canvas)

  const raycaster = new Raycaster()
  const plane = new Plane()
  const normal = new Vector3()
  const hit = new Vector3()

  /** Lifts the bars near the pointer. */
  function onPointerMove(event: PointerEvent) {
    const box = canvas.getBoundingClientRect()
    pointer.set(((event.clientX - box.left) / box.width) * 2 - 1, 1 - ((event.clientY - box.top) / box.height) * 2)
    raycaster.setFromCamera(pointer, camera)
    plane.setFromNormalAndCoplanarPoint(normal.set(0, 0, 1).transformDirection(ring.matrixWorld), tilt.position)
    if (raycaster.ray.intersectPlane(plane, hit)) {
      ring.worldToLocal(hit)
      BARS.forEach((bar, i) => {
        if (bar.part === "unconfirmed") return
        const x = Math.cos(bar.angle) * RADIUS - hit.x
        const y = Math.sin(bar.angle) * RADIUS - hit.y
        ripples[i] = Math.max(ripples[i], 0.75 * Math.exp(-(x * x + y * y) / 0.18))
      })
    }
    wake()
  }
  function onPointerLeave() {
    pointer.set(0, 0)
    wake()
  }
  function speak() {
    if (still) return
    voice = 1
    wake()
  }
  function onContextLost() {
    cancelAnimationFrame(frame)
    frame = 0
    visible = false
    watching.disconnect()
    onLost()
  }

  canvas.addEventListener("webglcontextlost", onContextLost)
  if (!still) {
    canvas.addEventListener("pointermove", onPointerMove)
    canvas.addEventListener("pointerleave", onPointerLeave)
    canvas.addEventListener("click", speak)
  }

  return {
    focus(part) {
      if (part === focused) return
      focused = part
      if (part === "unconfirmed" && !still) sweep = 1
      wake()
    },
    speak,
    dispose() {
      cancelAnimationFrame(frame)
      resizing.disconnect()
      watching.disconnect()
      canvas.removeEventListener("webglcontextlost", onContextLost)
      canvas.removeEventListener("pointermove", onPointerMove)
      canvas.removeEventListener("pointerleave", onPointerLeave)
      canvas.removeEventListener("click", speak)
      bars.dispose()
      barGeometry.dispose()
      barMaterial.dispose()
      beadGeometry.dispose()
      beadMaterial.dispose()
      renderer.dispose()
    },
  }
}
