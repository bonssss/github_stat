import { motion } from 'motion/react'
import CountUp from './CountUp.jsx'

const RANGES = [[7, '7D'], [30, '30D'], [90, '90D'], [365, '1Y']]

function Sparkline({ values }) {
  const max = Math.max(1, ...values)
  const points = values.map((v, i) => [(i / Math.max(1, values.length - 1)) * 300, 94 - (v / max) * 86])
  const line = `M${points.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join('L')}`
  return (
    <svg className="spark" viewBox="0 0 300 100" preserveAspectRatio="none" aria-hidden="true">
      <path d={`${line}L300,100L0,100Z`} fill="#0c0e0a" opacity=".12" />
      <motion.path
        key={line}
        d={line}
        fill="none"
        stroke="#0c0e0a"
        strokeWidth="2.5"
        vectorEffect="non-scaling-stroke"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.6 }}
      />
    </svg>
  )
}

export default function Snapshot({ data, error, loading, days, onDays }) {
  return (
    <section className="block">
      <div className="block-head">
        <div>
          <h2>Recent activity</h2>
          <p>{data?.period ?? 'Loading…'}</p>
        </div>
        <div className="segmented" role="group" aria-label="Time range">
          {RANGES.map(([value, label]) => (
            <button key={value} aria-pressed={days === value} onClick={() => onDays(value)}>
              {days === value && <motion.i layoutId="range" />}
              <span>{label}</span>
            </button>
          ))}
        </div>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {!data && !error && <div className="skeleton" />}
      {data && (
        <div className="snapshot" aria-busy={loading}>
          <div className="commits">
            <h3>Commits in {data.days} days</h3>
            <strong><CountUp value={data.commits} /></strong>
            {data.commits == null && <p>GitHub didn’t return a commit count. Try again later.</p>}
            {data.delta_pct != null && (
              <p>{data.delta_pct >= 0 ? '▲' : '▼'} {Math.abs(data.delta_pct)}% vs previous {data.days} days</p>
            )}
            {data.per_active_day != null && <p>{data.per_active_day} per active day</p>}
            <Sparkline values={data.sparkline} />
          </div>
          <dl className="metrics">
            {[
              ['PRs opened', data.prs],
              ['PRs merged', data.merged],
              ['PRs reviewed', data.reviews],
              ['Repos worked on', data.projects],
              ['Active days', data.active_days],
              ['Current streak', data.streak],
              ['Best streak', data.best_streak],
            ].map(([label, value]) => (
              <div key={label}><dt>{label}</dt><dd><CountUp value={value} /></dd></div>
            ))}
          </dl>
        </div>
      )}
    </section>
  )
}
