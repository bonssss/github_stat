import { useState } from 'react'
import { cleanUsername, isValidUsername } from '../lib.js'

const EXAMPLES = ['octocat', 'torvalds', 'bonssss']

export default function SearchForm({ initial, busy, onSearch }) {
  const [value, setValue] = useState(initial)
  const [invalid, setInvalid] = useState(false)

  function submit(event) {
    event.preventDefault()
    const name = cleanUsername(value)
    if (isValidUsername(name)) onSearch(name)
    else setInvalid(true)
  }

  return (
    <div className="search-wrap">
      <form className="search" onSubmit={submit}>
        <span aria-hidden="true">@</span>
        <input
          value={value}
          onChange={(e) => { setValue(e.target.value); setInvalid(false) }}
          placeholder="GitHub username"
          aria-label="GitHub username"
          aria-invalid={invalid}
          autoComplete="off"
          autoCapitalize="none"
          spellCheck="false"
        />
        <button className="primary" disabled={busy}>{busy ? 'Loading…' : 'Explore'}</button>
      </form>
      {invalid ? (
        <p className="hint bad" role="alert">Use letters, numbers and single hyphens, up to 39 characters.</p>
      ) : (
        <p className="hint">
          Try {EXAMPLES.map((name) => (
            <button key={name} type="button" className="link" onClick={() => onSearch(name)}>{name}</button>
          ))}
        </p>
      )}
    </div>
  )
}
