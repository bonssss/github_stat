import { drawSkyline } from './components/Skyline.jsx'
import { formatNumber } from './lib.js'

const WIDTH = 1200
const HEIGHT = 630 // the usual size for social media previews
const SCALE = 2 // draw at double size so the image stays sharp
const FONT = 'ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'

function makeCanvas(width, height) {
  const canvas = document.createElement('canvas')
  canvas.width = width * SCALE
  canvas.height = height * SCALE
  const ctx = canvas.getContext('2d')
  ctx.scale(SCALE, SCALE)
  return [canvas, ctx]
}

/** Draw a shareable PNG of someone's year. Resolves to a Blob. */
export function createPoster({ profile, activity }, { heatmap, best_streak: bestStreak }) {
  const [canvas, ctx] = makeCanvas(WIDTH, HEIGHT)
  ctx.fillStyle = '#0c0e0a'
  ctx.fillRect(0, 0, WIDTH, HEIGHT)
  const glow = ctx.createRadialGradient(800, 270, 0, 800, 270, 520)
  glow.addColorStop(0, '#26310f')
  glow.addColorStop(1, '#0c0e0a00')
  ctx.fillStyle = glow
  ctx.fillRect(0, 0, WIDTH, HEIGHT)

  // drawSkyline clears its canvas first, so it gets its own and is copied over.
  const [city, cityCtx] = makeCanvas(780, 557)
  drawSkyline(cityCtx, 780, 557, heatmap)
  ctx.drawImage(city, 400, 0, 780, 557)

  const text = (value, x, y, size, color, weight = 800, maxWidth = Infinity) => {
    ctx.font = `${weight} ${size}px ${FONT}`
    const fitted = Math.min(size, (size * maxWidth) / ctx.measureText(value).width)
    ctx.font = `${weight} ${fitted}px ${FONT}`
    ctx.fillStyle = color
    ctx.fillText(value, x, y)
  }
  text(profile.name, 56, 112, 60, '#f2f5e8', 800, 520)
  text(`@${profile.username}`, 56, 154, 26, '#c8f542', 600, 420)
  text('53 weeks on GitHub', 56, 190, 20, '#a0a998', 400)

  const stats = [
    ['Followers', profile.followers],
    ['Stars', activity.total_stars],
    ['PRs this past year', activity.prs_year],
    ['Best streak, days', bestStreak],
  ].filter(([, value]) => value != null)
  stats.forEach(([label, value], i) => {
    text(label, 56 + i * 280, 542, 18, '#a0a998', 400)
    text(formatNumber(value), 56 + i * 280, 586, 40, '#f2f5e8', 800, 250)
  })

  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error('Could not create the image'))), 'image/png')
  })
}
