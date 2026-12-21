import { useEffect, useState } from 'react'
import { apiFetch } from '../api.js'
import Label from './Label.jsx'
import { isFulfilled } from '../field_fulfillment.js'

// A searchable city picker, the same shape as CiiuField -- the catalog (seed_data/cities.csv) is
// too long for a plain <select>, so this searches GET /catalogs/cities?q= as the user types
// (debounced) instead. Unlike a CIIU code, a city has no short code worth showing next to its
// name, so the option list and the resolved value are just the description on its own.
export default function CityField({ label, mandatory = true, fulfilled, value, onChange, token }) {
  const done = mandatory && isFulfilled(value, fulfilled)
  const pending = mandatory && !done
  const [query, setQuery] = useState('')
  const [resolvedLabel, setResolvedLabel] = useState('')
  const [results, setResults] = useState([])
  const [open, setOpen] = useState(false)
  const [focused, setFocused] = useState(false)

  // Resolves the description for a city that's already set (loaded from a saved entry), once --
  // city_id is a plain sequential number with no text of its own to search by (unlike a CIIU
  // code, which is itself part of what SEARCH_CIIU_CODES matches against), so this reads the
  // whole catalog rather than searching it.
  useEffect(() => {
    if (value == null) {
      setResolvedLabel('')
      return
    }
    let cancelled = false
    apiFetch('/catalogs/cities', { token })
      .then(({ items }) => {
        const match = items.find((item) => item.id === value)
        if (!cancelled && match) setResolvedLabel(match.description)
      })
      .catch(() => {})
    return () => { cancelled = true }
  }, [value, token])

  useEffect(() => {
    if (!query) {
      setResults([])
      return
    }
    let cancelled = false
    const timeout = setTimeout(() => {
      apiFetch(`/catalogs/cities?q=${encodeURIComponent(query)}`, { token })
        .then(({ items }) => { if (!cancelled) setResults(items) })
        .catch(() => {})
    }, 300)
    return () => {
      cancelled = true
      clearTimeout(timeout)
    }
  }, [query, token])

  function pick(item) {
    onChange(item.id)
    setResolvedLabel(item.description)
    setQuery('')
    setResults([])
    setOpen(false)
    setFocused(false)
  }

  return (
    <label className="field">
      <Label mandatory={mandatory && !done}>{label}</Label>
      <div className="ciiu-field">
        <input
          className={`field-input${pending ? ' field-input-pending' : ''}`}
          placeholder="Buscar ciudad"
          value={focused ? query : (query || resolvedLabel)}
          onChange={(event) => {
            setQuery(event.target.value)
            setOpen(true)
          }}
          onFocus={() => { setFocused(true); setOpen(true) }}
          onBlur={() => setTimeout(() => { setFocused(false); setOpen(false); setQuery('') }, 150)}
        />
        {open && results.length > 0 && (
          <div className="ciiu-field-results">
            {results.map((item) => (
              <button type="button" key={item.id} className="ciiu-field-option" onMouseDown={() => pick(item)}>
                {item.description}
              </button>
            ))}
          </div>
        )}
      </div>
    </label>
  )
}
