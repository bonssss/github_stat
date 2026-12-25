import { useState } from 'react'
import { createPoster } from '../poster.js'

const LABELS = { idle: 'Save as image', done: 'Saved', failed: 'Couldn’t save. Try again' }

export default function SavePoster({ profile, activity }) {
  const [status, setStatus] = useState('idle')

  async function save() {
    try {
      const url = URL.createObjectURL(await createPoster(profile, activity))
      const link = document.createElement('a')
      link.href = url
      link.download = `${profile.profile.username}-github-year.png`
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 10_000) // leave time for the download to start
      setStatus('done')
      setTimeout(() => setStatus('idle'), 2500)
    } catch {
      setStatus('failed')
    }
  }

  return <button className="secondary save" onClick={save} aria-live="polite">{LABELS[status]}</button>
}
