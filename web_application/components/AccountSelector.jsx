import { useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { collapseTransition, collapseVariants } from '../motion-presets.js'

function normalize(text) {
  return text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
}

function initials(name) {
  const [first, second] = name.trim().split(/\s+/)
  return ((first?.[0] ?? '') + (second?.[0] ?? '')).toUpperCase()
}

// Closed: shows the selected account. Open (click the closed row, or focus the input when
// nothing's selected yet): the row becomes an empty, focused search input, and every other
// account appears below it, filterable by name and scrolling past a certain height instead of
// growing past the screen as the account list grows. Picking one switches to it and closes;
// blurring without picking just closes back to whatever was selected before.
//
// The header (input vs. closed row) and the options list are both rendered unconditionally below
// -- only their own contents swap on open/selected -- so AnimatePresence stays mounted across
// every toggle instead of remounting with the rest of the tree, which is what actually plays its
// collapse/expand transition instead of snapping the list open or closed.
export default function AccountSelector({ options, value, onChange }) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const selected = options.find((option) => option.user_id === value)

  if (options.length === 0) return null

  const showInput = open || !selected
  const pool = selected ? options.filter((option) => option.user_id !== selected.user_id) : options
  const matches = query ? pool.filter((option) => normalize(option.name).includes(normalize(query))) : pool

  const closeWithoutSelecting = () => setTimeout(() => {
    setOpen(false)
    setQuery('')
  }, 150)

  return (
    <div className="account-selector">
      {showInput ? (
        <div className="account-selector-search">
          <i className="fi fi-rr-search" aria-hidden="true" />
          <input
            type="text"
            placeholder="Buscar usuario"
            value={query}
            autoFocus={open && !!selected}
            onChange={(event) => setQuery(event.target.value)}
            onFocus={() => setOpen(true)}
            onBlur={closeWithoutSelecting}
          />
        </div>
      ) : (
        <button type="button" className="account-selector-row" onClick={() => setOpen(true)}>
          <span className="account-selector-identity">
            <span className="process-symbol account-avatar" aria-hidden="true">{initials(selected.name)}</span>
            <span className="account-selector-info">
              <span className="text-subheading account-selector-name">{selected.name}</span>
              <span className="text-caption account-selector-role">{selected.tier.description}</span>
            </span>
          </span>
          <i className="fi fi-rr-caret-right" aria-hidden="true" />
        </button>
      )}
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            key="options"
            initial="collapsed"
            animate="open"
            exit="collapsed"
            variants={collapseVariants}
            transition={collapseTransition}
            style={{ overflow: 'hidden' }}
          >
            <div className="account-selector-divider" />
            <div className="account-selector-list">
              {matches.map((option) => (
                <button
                  key={option.user_id}
                  type="button"
                  className="account-selector-row account-selector-row-option"
                  onClick={() => {
                    onChange(option.user_id)
                    setOpen(false)
                    setQuery('')
                  }}
                >
                  <span className="account-selector-identity">
                    <span className="process-symbol account-avatar" aria-hidden="true">{initials(option.name)}</span>
                    <span className="account-selector-info">
                      <span className="text-body account-selector-name">{option.name}</span>
                      <span className="text-caption account-selector-role">{option.tier.description}</span>
                    </span>
                  </span>
                </button>
              ))}
              {matches.length === 0 && <p className="text-body-small account-selector-empty">Sin resultados.</p>}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
