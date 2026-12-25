import { useState } from 'react'
import { motion } from 'motion/react'
import Leaderboard from './components/Leaderboard.jsx'
import Profile from './components/Profile.jsx'
import Repos from './components/Repos.jsx'
import SearchForm from './components/SearchForm.jsx'
import Skyline from './components/Skyline.jsx'
import Snapshot from './components/Snapshot.jsx'
import { useApi, useHashUser, useStoredState } from './lib.js'

const MAX_BOARD = 8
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
  const [board, setBoard] = useStoredState('ghstat_board', ['octocat', 'torvalds', 'bonssss'])

  const profile = useApi(user && `/api/user/${user}`)
  const ready = profile.data && !profile.loading
  // Wait for the profile: Flask caches it, so the second call reuses it and saves rate limit.
  const activity = useApi(ready ? `/api/activity/${user}?days=${days}` : null)

  const onBoard = (name) => board.some((u) => u.toLowerCase() === name.toLowerCase())
  const addToBoard = (name) => {
    if (!onBoard(name)) setBoard([...board, name].slice(-MAX_BOARD))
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
            <SearchForm key={user} initial={user ?? ''} busy={profile.loading} onSearch={openUser} />
          </div>
          <figure>
            <Skyline heatmap={heatmap} />
            <figcaption aria-live="polite">{caption}</figcaption>
          </figure>
        </section>

        {profile.error && <p className="error" role="alert">{profile.error}</p>}

        {ready && (
          <>
            <Profile
              key={profile.data.profile.username}
              data={profile.data}
              onBoard={onBoard(profile.data.profile.username)}
              onAdd={addToBoard}
            />
            <Snapshot {...activity} days={days} onDays={setDays} />
            <Repos repos={profile.data.repos} />
          </>
        )}

        <Leaderboard
          users={board}
          onAdd={addToBoard}
          onRemove={(name) => setBoard(board.filter((u) => u.toLowerCase() !== name.toLowerCase()))}
          onOpen={openFromBoard}
        />
      </main>
      <footer>Live data from GitHub, cached for up to 15 minutes.</footer>
    </div>
  )
}
