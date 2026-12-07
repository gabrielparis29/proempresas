import { useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { collapseTransition, collapseVariants } from '../motion-presets.js'

function normalize(text) {
  return text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
}

// Closed: shows the selected account. Open: shows it again (now with a down caret) plus
// every other option below it, each clickable to switch and close. With no account selected yet
// (nothing remembered from a previous sign-in), it's a search input instead: typing filters the
// list by name, and picking a result switches it straight to the normal closed selector above.
export default function AccountSelector({ options, value, onChange }) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const selected = options.find((option) => option.user_id === value)

  if (options.length === 0) return null

  if (!selected) {
    const matches = query ? options.filter((option) => normalize(option.name).includes(normalize(query))) : options

    return (
      <div className="account-selector">
        <div className="account-selector-search">
          <i className="fi fi-rr-search" aria-hidden="true" />
          <input
            type="text"
            placeholder="Buscar usuario"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onFocus={() => setOpen(true)}
            onBlur={() => setTimeout(() => setOpen(false), 150)}
          />
        </div>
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
              {matches.map((option) => (
                <button
                  key={option.user_id}
                  type="button"
                  className="account-selector-row"
                  onClick={() => {
                    onChange(option.user_id)
                    setOpen(false)
                  }}
                >
                  <span className="account-selector-info">
                    <span className="text-heading account-selector-name">{option.name}</span>
                    <span className="text-body-small account-selector-role">{option.tier.description}</span>
                  </span>
                </button>
              ))}
              {matches.length === 0 && <p className="text-body-small account-selector-empty">Sin resultados.</p>}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    )
  }

  const others = options.filter((option) => option.user_id !== selected.user_id)

  return (
    <div className="account-selector">
      <button type="button" className="account-selector-row" onClick={() => setOpen((isOpen) => !isOpen)}>
        <span className="account-selector-info">
          <span className="text-heading account-selector-name">{selected.name}</span>
          <span className="text-body-small account-selector-role">{selected.tier.description}</span>
        </span>
        <i className={`fi ${open ? 'fi-rr-caret-down' : 'fi-rr-caret-right'}`} aria-hidden="true" />
      </button>
      <AnimatePresence initial={false}>
        {open && others.length > 0 && (
          <motion.div
            key="others"
            initial="collapsed"
            animate="open"
            exit="collapsed"
            variants={collapseVariants}
            transition={collapseTransition}
            style={{ overflow: 'hidden' }}
          >
            <div className="account-selector-divider" />
            {others.map((option) => (
              <button
                key={option.user_id}
                type="button"
                className="account-selector-row"
                onClick={() => {
                  onChange(option.user_id)
                  setOpen(false)
                }}
              >
                <span className="account-selector-info">
                  <span className="text-heading account-selector-name">{option.name}</span>
                  <span className="text-body-small account-selector-role">{option.tier.description}</span>
                </span>
              </button>
            ))}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}