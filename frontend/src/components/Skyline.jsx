import { useEffect, useRef } from 'react'
import { useReducedMotion } from 'motion/react'

const WEEKS = 53
const DAYS = 7
// The year is folded into two rows so blocks stay large: older half behind, recent half in front.
const COLS = 27
const ROWS = DAYS * 2 + 1.5
const HEIGHTS = [0.12, 0.7, 1.4, 2.2, 3.2] // block height per activity level, in block widths
const TILT = 0.5 // 0 = seen from the side, 1 = seen from above
const ANGLE = 0.68 // resting rotation in radians
const SWING = 0.2 // how far the pointer can turn it
// [top, left side, right side] per activity level
const COLORS = [
  ['#23281f', '#171b14', '#1c2018'],
  ['#4b6320', '#2c3b12', '#394c18'],
  ['#7c9f26', '#4a6114', '#60801c'],
  ['#a8d02f', '#658019', '#84a823'],
  ['#d4fb55', '#86a823', '#aed43a'],
]

function draw(ctx, width, height, heights, angle) {
  const unit = width / (Math.hypot(COLS, ROWS) + 0.5)
  const cos = Math.cos(angle)
  const sin = Math.sin(angle)
  const project = (x, z, y) => [
    width / 2 + ((x - COLS / 2) * cos - (z - ROWS / 2) * sin) * unit,
    height / 2 + (((x - COLS / 2) * sin + (z - ROWS / 2) * cos) * TILT + 1.4 - y) * unit,
  ]
  const face = (color, ...points) => {
    ctx.fillStyle = color
    ctx.beginPath()
    points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)))
    ctx.fill()
  }
  ctx.clearRect(0, 0, width, height)

  // Back to front, so nearer blocks cover the ones behind them.
  for (let half = 0; half < 2; half++) {
    for (let day = 0; day < DAYS; day++) {
      for (let col = 0; col < COLS; col++) {
        const week = half * COLS + col
        if (week >= WEEKS) continue
        const y = heights[week * DAYS + day]
        const level = HEIGHTS.reduce((best, h, i) => (y >= h - 0.05 ? i : best), 0)
        const [lid, left, right] = COLORS[level]
        const x0 = col + 0.06
        const x1 = col + 0.94
        const z0 = half * (DAYS + 1.5) + day + 0.06
        const z1 = z0 + 0.88
        const near = project(x1, z1, y)
        face(left, project(x0, z1, y), near, project(x1, z1, 0), project(x0, z1, 0))
        face(right, near, project(x1, z0, y), project(x1, z0, 0), project(x1, z1, 0))
        face(lid, project(x0, z0, y), project(x1, z0, y), near, project(x0, z1, y))
      }
    }
  }
}

/** One still frame at full height, for the saved image. */
export function drawSkyline(ctx, width, height, heatmap) {
  const heights = Array.from({ length: WEEKS * DAYS }, (_, i) => (
    HEIGHTS[heatmap[i % DAYS]?.[Math.floor(i / DAYS)] ?? 0]
  ))
  draw(ctx, width, height, heights, ANGLE)
}

/** 3D contribution calendar. With no data it shows a gentle decorative wave. */
export default function Skyline({ heatmap }) {
  const canvasRef = useRef(null)
  const heightsRef = useRef(new Float32Array(WEEKS * DAYS).fill(HEIGHTS[0]))
  const angleRef = useRef(ANGLE)
  const still = useReducedMotion()

  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')
    const heights = heightsRef.current
    const started = performance.now()
    let frame = 0
    let visible = true
    let pointer = 0 // -1 at the left edge of the window, 1 at the right
    let width = 0
    let height = 0

    function tick(now) {
      const time = (now - started) / 1000
      for (let week = 0; week < WEEKS; week++) {
        // Weeks rise one after another, oldest first.
        if (heatmap && !still && time < week * 0.018) break
        for (let day = 0; day < DAYS; day++) {
          const i = week * DAYS + day
          const target = heatmap
            ? HEIGHTS[heatmap[day]?.[week] ?? 0]
            : 0.75 + 0.7 * Math.sin((week % COLS) * 0.4 + day * 0.35 - (still ? 0 : time * 1.1))
          heights[i] = still ? target : heights[i] + (target - heights[i]) * 0.12
        }
      }
      const goal = ANGLE - pointer * SWING + Math.sin(time * 0.5) * 0.05
      angleRef.current = still ? ANGLE : angleRef.current + (goal - angleRef.current) * 0.06
      draw(ctx, width, height, heights, angleRef.current)
      frame = visible && !still ? requestAnimationFrame(tick) : 0
    }
    const start = () => { if (!frame) frame = requestAnimationFrame(tick) }

    const resize = new ResizeObserver(() => {
      const ratio = Math.min(window.devicePixelRatio || 1, 2)
      width = canvas.clientWidth
      height = canvas.clientHeight
      canvas.width = width * ratio
      canvas.height = height * ratio
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0)
      start()
    })
    // Stop drawing while scrolled out of view.
    const visibility = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting
      if (visible) start()
    })
    const onPointer = (e) => { pointer = (e.clientX / window.innerWidth) * 2 - 1 }

    resize.observe(canvas)
    visibility.observe(canvas)
    window.addEventListener('pointermove', onPointer)
    return () => {
      resize.disconnect()
      visibility.disconnect()
      window.removeEventListener('pointermove', onPointer)
      cancelAnimationFrame(frame)
    }
  }, [heatmap, still])

  return <canvas ref={canvasRef} className="skyline" aria-hidden="true" />
}
