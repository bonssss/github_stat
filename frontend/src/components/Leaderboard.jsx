import { useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { cleanUsername, formatNumber, isValidUsername, useApi } from '../lib.js'

// Metric name used in the request -> label, and the field the API answers with.
const METRICS = {
  followers: ['Followers', 'followers'],
  stars: ['Stars', 'total_stars'],
  commits: ['Commits / yr', 'commits_year'],
  prs: ['PRs / yr', 'prs_year'],
  repos: ['Repos', 'public_repos'],
}

export default function Leaderboard({ users, onAdd, onRemove, onOpen }) {
  const [metric, setMetric] = useState('followers')
  const [name, setName] = useState('')
  const [invalid, setInvalid] = useState(false)
  const query = new URLSearchParams({ users: users.join(','), metric })
  const { data, error, loading } = useApi(users.length ? `/api/leaderboard?${query}` : null)

  // Read the metric from the response, so old rows stay correct while a new tab loads.
  const field = METRICS[data?.metric ?? metric][1]
  const entries = data?.entries ?? []
  const max = Math.max(1, ...entries.map((e) => e[field] ?? 0))

  function submit(event) {
    event.preventDefault()
    const user = cleanUsername(name)
    if (!isValidUsername(user)) return setInvalid(true)
    onAdd(user)
    setName('')
  }

  return (
    <section className="block" id="leaderboard">
      <div className="block-head">
        <div><h2>Leaderboard</h2><p>Up to 8 developers. Select one to open their profile.</p></div>
        <div className="segmented" role="group" aria-label="Rank by">
          {Object.entries(METRICS).map(([key, [label]]) => (
            <button key={key} aria-pressed={metric === key} onClick={() => setMetric(key)}>
              {metric === key && <motion.i layoutId="metric" />}
              <span>{label}</span>
            </button>
          ))}
        </div>
      </div>

      {error && <p className="error" role="alert">{error}</p>}
      {users.length === 0 && <p className="empty">The board is empty. Add a username below.</p>}
      {loading && !data && <div className="skeleton" />}

      <ol className="board" aria-busy={loading}>
        <AnimatePresence initial={false}>
          {entries.map((entry) => (
            <motion.li
              key={entry.username.toLowerCase()}
              layout
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ type: 'spring', stiffness: 260, damping: 30 }}
            >
              <span className="rank">{entry.rank}</span>
              <button className="person" onClick={() => onOpen(entry.username)}>
                {entry.avatar ? <img src={entry.avatar} alt="" width="40" height="40" /> : <i />}
                <span><b>{entry.username}</b>{entry.error && <small>{entry.error}</small>}</span>
              </button>
              <div className="track">
                <motion.div initial={{ width: 0 }} animate={{ width: `${((entry[field] ?? 0) / max) * 100}%` }} />
              </div>
              <strong>{formatNumber(entry[field])}</strong>
              <button className="remove" aria-label={`Remove ${entry.username}`} onClick={() => onRemove(entry.username)}>×</button>
            </motion.li>
          ))}
        </AnimatePresence>
      </ol>

      <form className="add" onSubmit={submit}>
        <input
          value={name}
          onChange={(e) => { setName(e.target.value); setInvalid(false) }}
          placeholder="Add a GitHub username"
          aria-label="Add a GitHub username to the leaderboard"
          aria-invalid={invalid}
          autoComplete="off"
          autoCapitalize="none"
          spellCheck="false"
        />
        <button className="secondary">Add</button>
      </form>
      {invalid && <p className="hint bad" role="alert">That isn’t a valid GitHub username.</p>}
    </section>
  )
}
