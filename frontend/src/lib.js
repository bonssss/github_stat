import { useEffect, useState } from 'react'

const USERNAME = /^[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?$/

export const cleanUsername = (value) => value.trim().replace(/^@/, '')
export const isValidUsername = (value) => USERNAME.test(value)
export const formatNumber = (n) => (n == null ? '—' : Number(n).toLocaleString())

export async function requestJson(url, options) {
  const res = await fetch(url, options)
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
    requestJson(url, { signal: controller.signal })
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
