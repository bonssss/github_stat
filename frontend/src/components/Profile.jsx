import { motion } from 'motion/react'
import CountUp from './CountUp.jsx'

export default function Profile({ data, onBoard, onAdd }) {
  const { profile, activity } = data
  const facts = [profile.company, profile.location, profile.joined && `Joined ${profile.joined}`].filter(Boolean)
  const stats = [
    ['Followers', profile.followers],
    ['Following', profile.following],
    ['Public repos', profile.public_repos],
    ['Stars', activity.total_stars, 'latest 100 repos'],
    ['Commits', activity.commits_year, 'past year'],
    ['Pull requests', activity.prs_year, 'past year'],
    ['Merged', activity.merged_prs_year, 'past year'],
    ['Issues', activity.issues_year, 'past year'],
  ]

  return (
    <motion.section className="profile" initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }}>
      <div className="identity">
        <img src={profile.avatar} alt="" width="112" height="112" />
        <div>
          <h2>{profile.name}</h2>
          <p className="handle">@{profile.username}</p>
          {profile.bio && <p className="bio">{profile.bio}</p>}
          {facts.length > 0 && <p className="facts">{facts.join(' · ')}</p>}
        </div>
        <div className="actions">
          <a className="primary" href={profile.profile_url} target="_blank" rel="noreferrer">View on GitHub</a>
          <button className="secondary" disabled={onBoard} onClick={() => onAdd(profile.username)}>
            {onBoard ? 'On leaderboard' : 'Add to leaderboard'}
          </button>
        </div>
      </div>
      <dl className="stats">
        {stats.map(([label, value, note]) => (
          <div key={label} className="glow">
            <dt>{label}{note && <small>{note}</small>}</dt>
            <dd><CountUp value={value} /></dd>
          </div>
        ))}
      </dl>
    </motion.section>
  )
}
