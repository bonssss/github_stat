import { useEffect, useRef, useState } from 'react'
import { motion } from 'motion/react'
import Leaderboard from './components/Leaderboard.jsx'
import Profile from './components/Profile.jsx'
import Repos from './components/Repos.jsx'
import SavePoster from './components/SavePoster.jsx'
import SearchForm from './components/SearchForm.jsx'
import Skyline from './components/Skyline.jsx'
import Snapshot from './components/Snapshot.jsx'
import { requestJson, useApi, useHashUser } from './lib.js'

const BOARD_PAGE = 20
const HEADLINE = ['See', 'a', 'year', 'of', 'code', 'take', 'shape']

// Tells the hovered card where the pointer is; CSS draws the glow there.
function moveGlow(event) {
  const card = event.target.closest('.glow')
  if (!card) return
  const box = card.getBoundingClientRect()
  card.style.setProperty('--x', `${event.clientX - box.left}px`)
  card.style.setProperty('--y', `${event.clientY - box.top}px`)
}

export default function App() {
  const [user, openUser] = useHashUser()
  const [days, setDays] = useState(30)
  const [metric, setMetric] = useState('followers')
  const [boardLimit, setBoardLimit] = useState(BOARD_PAGE)
  const [boardVersion, setBoardVersion] = useState(0) // raised after a change, to load the board again
  const [boardError, setBoardError] = useState(null)
  const [ownerKey, setOwnerKey] = useState('')

  const profile = useApi(user && `/api/user/${user}`)
  const ready = profile.data && !profile.loading
  // Wait for the profile: Flask caches it, so the second call reuses it and saves rate limit.
  const activity = useApi(ready ? `/api/activity/${user}?days=${days}` : null)

  // The board lives on the server, so every visitor sees the same one.
  const query = new URLSearchParams({ metric, user: user ?? '', limit: boardLimit, v: boardVersion })
  const board = useApi(`/api/board?${query}`)

  async function changeBoard(method, name) {
    setBoardError(null)
    try {
      const headers = ownerKey ? { Authorization: `Bearer ${ownerKey}` } : {}
      await requestJson(`/api/board/${name}`, { method, headers })
      setBoardVersion((v) => v + 1)
      return true
    } catch (err) {
      setBoardError(err.message)
      return false
    }
  }
  const addToBoard = (name) => changeBoard('POST', name)

  // Numbers are saved when someone is added. Quietly refresh the oldest ones, once per visit each.
  const refreshed = useRef(new Set())
  const stale = board.data?.stale
  useEffect(() => {
    if (!stale || refreshed.current.has(stale)) return
    refreshed.current.add(stale)
    requestJson(`/api/board/${stale}`, { method: 'POST' }).catch(() => {})
  }, [stale])

  // A searched user joins the leaderboard once GitHub confirms they exist. Remembering the
  // search means that opening a shared link doesn't add anyone.
  const searched = useRef(null)
  const loadedName = ready ? profile.data.profile.username : null
  useEffect(() => {
    if (!loadedName || loadedName.toLowerCase() !== searched.current) return
    searched.current = null
    addToBoard(loadedName)
  }, [loadedName])
  const search = (name) => {
    if (loadedName?.toLowerCase() === name.toLowerCase()) addToBoard(loadedName) // already open
    else searched.current = name.toLowerCase()
    openUser(name)
  }
  const openFromBoard = (name) => {
    openUser(name)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const heatmap = ready ? activity.data?.heatmap : null
  const hasCalendar = heatmap?.some((row) => row.some(Boolean))
  let caption = 'Search a profile to build its year as a skyline.'
  if (profile.error || activity.error) caption = 'No skyline to show.'
  else if (user && !activity.data) caption = `Building @${user}’s year…`
  else if (heatmap) {
    caption = hasCalendar
      ? `@${activity.data.username}’s last 53 weeks, most recent in front. Taller blocks are busier days.`
      : `No public contribution calendar found for @${activity.data.username}.`
  }

  return (
    <div className="shell" onPointerMove={moveGlow}>
      <header className="topbar">
        <a className="brand" href="#">GitHub<b>Stat</b></a>
        <a href="#leaderboard" onClick={(e) => {
          e.preventDefault() // the hash is reserved for the selected user
          document.getElementById('leaderboard').scrollIntoView({ behavior: 'smooth' })
        }}>Leaderboard</a>
      </header>

      <main>
        <section className="hero">
          <div className="hero-copy">
            <h1 aria-label={HEADLINE.join(' ')}>
              {HEADLINE.map((word, i) => (
                <span key={word} className="word" aria-hidden="true">
                  <motion.span
                    className={i > 4 ? 'lit' : undefined}
                    initial={{ y: '110%' }}
                    animate={{ y: 0 }}
                    transition={{ delay: i * 0.06, duration: 0.7, ease: [0.2, 0.8, 0.2, 1] }}
                  >{word}</motion.span>
                </span>
              ))}
            </h1>
            <SearchForm key={user} initial={user ?? ''} busy={profile.loading} onSearch={search} />
          </div>
          <figure>
            <Skyline heatmap={heatmap} />
            <figcaption aria-live="polite">{caption}</figcaption>
            {hasCalendar && <SavePoster key={user} profile={profile.data} activity={activity.data} />}
          </figure>
        </section>

        {profile.error && <p className="error" role="alert">{profile.error}</p>}

        {ready && (
          <>
            <Profile
              key={profile.data.profile.username}
              data={profile.data}
              onBoard={board.data?.viewed?.username === loadedName}
              onAdd={addToBoard}
            />
            <Snapshot {...activity} days={days} onDays={setDays} />
            <Repos repos={profile.data.repos} />
          </>
        )}

        <Leaderboard
          board={board}
          error={boardError}
          metric={metric}
          onMetric={(next) => { setMetric(next); setBoardLimit(BOARD_PAGE) }}
          onMore={() => setBoardLimit(board.data.entries.length + BOARD_PAGE)}
          ownerKey={ownerKey}
          onOwnerKey={setOwnerKey}
          onAdd={addToBoard}
          onRemove={(name) => changeBoard('DELETE', name)}
          onOpen={openFromBoard}
        />
      </main>
      <footer>Profiles are live from GitHub, cached for up to 15 minutes. Leaderboard numbers are saved when someone is added or refreshed.</footer>
    </div>
  )
}
