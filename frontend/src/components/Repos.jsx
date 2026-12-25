import { motion } from 'motion/react'
import { formatNumber } from '../lib.js'

export default function Repos({ repos }) {
  return (
    <section className="block">
      <div className="block-head"><h2>Recently updated repositories</h2></div>
      {repos.length === 0 && <p className="empty">No public repositories yet.</p>}
      <ul className="repos">
        {repos.map((repo, i) => (
          <motion.li
            key={repo.url}
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ delay: i * 0.05 }}
          >
            <a className="glow" href={repo.url} target="_blank" rel="noreferrer">
              <h3>{repo.name}</h3>
              <p>{repo.description}</p>
              <small><b>★ {formatNumber(repo.stars)}</b><span>{repo.language}</span><span>Updated {repo.updated}</span></small>
            </a>
          </motion.li>
        ))}
      </ul>
    </section>
  )
}
