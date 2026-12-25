import { useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { cleanUsername, formatNumber, isValidUsername } from '../lib.js'

// Metric name used in the request -> label, and the field the API answers with.
const METRICS = {
  followers: ['Followers', 'followers'],
  stars: ['Stars', 'total_stars'],
  commits: ['Commits / yr', 'commits_year'],
  prs: ['PRs / yr', 'prs_year'],
  repos: ['Repos', 'public_repos'],
}

// The owner opens /?manage to get the key field and the remove buttons.
const MANAGING = new URLSearchParams(window.location.search).has('manage')

export default function Leaderboard({ board, error, metric, onMetric, onMore, ownerKey, onOwnerKey, onAdd, onRemove, onOpen }) {
  const [name, setName] = useState('')
  const [invalid, setInvalid] = useState(false)
  const [adding, setAdding] = useState(false)
  const { data, loading } = board
  const canRemove = MANAGING && ownerKey !== ''

  // Read the metric from the response, so old rows stay correct while a new tab loads.
  const field = METRICS[data?.metric ?? metric][1]
  const entries = data?.entries ?? []
  const viewed = data?.viewed
  // Someone below the top still sees their own rank, as a last row.
  const rows = viewed && viewed.rank > entries.length ? [...entries, viewed] : entries
  const max = Math.max(1, ...entries.map((e) => e[field] ?? 0))
  const problem = error ?? board.error

  async function submit(event) {
    event.preventDefault()
    const user = cleanUsername(name)
    if (!isValidUsername(user)) return setInvalid(true)
    setAdding(true)
    if (await onAdd(user)) setName('')
    setAdding(false)
  }

  return (
    <section className="block" id="leaderboard">
      <div className="block-head">
        <div><h2>Leaderboard</h2><p>
          {data && data.total > entries.length ? `Top ${entries.length} of ${data.total} developers` : 'One board'}, shared by every visitor. Select a name to open their profile.
        </p></div>
        <div className="segmented" role="group" aria-label="Rank by">
          {Object.entries(METRICS).map(([key, [label]]) => (
            <button key={key} aria-pressed={metric === key} onClick={() => onMetric(key)}>
              {metric === key && <motion.i layoutId="metric" />}
              <span>{label}</span>
            </button>
          ))}
        </div>
      </div>

      {problem && <p className="error" role="alert">{problem}</p>}
      {data && !data.shared && <p className="hint">No database is connected, so this list is temporary and not shared.</p>}
      {data && entries.length === 0 && <p className="empty">Nobody is here yet. Search your GitHub name to be first.</p>}
      {loading && !data && <div className="skeleton" />}

      <ol className={canRemove ? 'board managed' : 'board'} aria-busy={loading}>
        <AnimatePresence initial={false}>
          {rows.map((entry) => (
            <motion.li
              key={entry.username.toLowerCase()}
              layout
              className={entry.username === viewed?.username ? 'viewed' : undefined}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ type: 'spring', stiffness: 260, damping: 30 }}
            >
              <span className="rank">{entry.rank}</span>
              <button className="person" onClick={() => onOpen(entry.username)}>
                {entry.avatar ? <img src={entry.avatar} alt="" width="40" height="40" loading="lazy" /> : <i />}
                <span><b>{entry.username}</b></span>
              </button>
              <div className="track">
                <motion.div initial={{ width: 0 }} animate={{ width: `${((entry[field] ?? 0) / max) * 100}%` }} />
              </div>
              <strong>{formatNumber(entry[field])}</strong>
              {canRemove && (
                <button className="remove" aria-label={`Remove ${entry.username}`} onClick={() => onRemove(entry.username)}>×</button>
              )}
            </motion.li>
          ))}
        </AnimatePresence>
      </ol>
      {data && data.total > entries.length && (
        <button className="secondary more" disabled={loading} onClick={onMore}>{loading ? 'Loading…' : 'Show more'}</button>
      )}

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
        <button className="secondary" disabled={adding}>{adding ? 'Adding…' : 'Add'}</button>
      </form>
      {invalid && <p className="hint bad" role="alert">That isn’t a valid GitHub username.</p>}
      {MANAGING && (
        <div className="add">
          <input
            type="password"
            value={ownerKey}
            onChange={(e) => onOwnerKey(e.target.value)}
            placeholder="Owner key, to remove people"
            aria-label="Owner key"
            autoComplete="off"
          />
        </div>
      )}
    </section>
  )
}
