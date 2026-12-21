import { useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { apiFetch } from '../api.js'
import Label from './Label.jsx'
import { popoverVariants } from '../motion-presets.js'
import { isFulfilled } from '../field_fulfillment.js'

// Matches Figma's searchable Código CIIU select -- 506 catalog rows is too many for a plain
// <select>, so this searches GET /catalogs/ciiu-codes?q= as the user types (debounced) instead.
export default function CiiuField({ label, mandatory = true, fulfilled, value, onChange, token }) {
  const done = mandatory && isFulfilled(value, fulfilled)
  const pending = mandatory && !done
  const [query, setQuery] = useState('')
  const [resolvedLabel, setResolvedLabel] = useState('')
  const [results, setResults] = useState([])
  const [open, setOpen] = useState(false)
  const [focused, setFocused] = useState(false)

  // Resolves the description for a code that's already set (loaded from a saved entry), once.
  useEffect(() => {
    if (!value) {
      setResolvedLabel('')
      return
    }
    let cancelled = false
    apiFetch(`/catalogs/ciiu-codes?q=${encodeURIComponent(value)}`, { token })
      .then(({ items }) => {
        const match = items.find((item) => item.id === value)
        if (!cancelled && match) setResolvedLabel(`${match.id} - ${match.description}`)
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
      apiFetch(`/catalogs/ciiu-codes?q=${encodeURIComponent(query)}`, { token })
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
    setResolvedLabel(`${item.id} - ${item.description}`)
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
          placeholder="Buscar código CIIU"
          value={focused ? query : (query || resolvedLabel)}
          onChange={(event) => {
            setQuery(event.target.value)
            setOpen(true)
          }}
          onFocus={() => { setFocused(true); setOpen(true) }}
          onBlur={() => setTimeout(() => { setFocused(false); setOpen(false); setQuery('') }, 150)}
        />
        <AnimatePresence>
          {open && results.length > 0 && (
            <motion.div className="ciiu-field-results" {...popoverVariants} transition={{ duration: 0.15 }}>
              {results.map((item) => (
                <button type="button" key={item.id} className="ciiu-field-option" onMouseDown={() => pick(item)}>
                  {item.id} - {item.description}
                </button>
              ))}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </label>
  )
}