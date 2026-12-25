import { useEffect, useState } from 'react'

const USERNAME = /^[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?$/

export const cleanUsername = (value) => value.trim().replace(/^@/, '')
export const isValidUsername = (value) => USERNAME.test(value)
export const formatNumber = (n) => (n == null ? '—' : Number(n).toLocaleString())

async function getJson(url, signal) {
  const res = await fetch(url, { signal })
  const body = await res.json().catch(() => null)
  if (!body) throw new Error('Cannot reach the API. Start it with: python web_app.py')
  if (!res.ok) throw new Error(body.error || 'Request failed')
  return body
}

/** Fetch JSON whenever `url` changes. A null url means "nothing to load". */
export function useApi(url) {
  const [state, setState] = useState({ url: null, data: null, error: null })

  useEffect(() => {
    if (!url) return
    const controller = new AbortController() // cancels a slow, outdated request
    getJson(url, controller.signal)
      .then((data) => setState({ url, data, error: null }))
      .catch((err) => {
        if (!controller.signal.aborted) setState({ url, data: null, error: err.message })
      })
    return () => controller.abort()
  }, [url])

  if (!url) return { data: null, error: null, loading: false }
  // Until the new url settles, `data` still holds the previous result.
  return { data: state.data, error: state.url === url ? state.error : null, loading: state.url !== url }
}

export function useStoredState(key, initial) {
  const [value, setValue] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(key))
      return Array.isArray(saved) ? saved.filter((v) => typeof v === 'string') : initial
    } catch {
      return initial
    }
  })
  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify(value))
    } catch {
      // Storage can be blocked; the page still works without it.
    }
  }, [key, value])
  return [value, setValue]
}

/** The selected user lives in the URL (#octocat), so links and the back button work. */
export function useHashUser() {
  const read = () => {
    const user = window.location.hash.slice(1)
    return isValidUsername(user) ? user : null
  }
  const [user, setUser] = useState(read)
  useEffect(() => {
    const onChange = () => setUser(read())
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  return [user, (next) => { window.location.hash = next }]
}
