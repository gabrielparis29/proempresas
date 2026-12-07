import { AnimatePresence, motion } from 'motion/react'

// Replaces a Guardar button on an autosaving screen -- the only feedback that a change actually
// went through (or didn't), since there's no click to wait on anymore. dirty covers the debounce
// window before the request even goes out, so the indicator flips to "Guardando" the moment
// something changes, not just once the network call starts.
export const AUTOSAVE_DELAY_MS = 900

function fade(key, className, children) {
  return (
    <motion.div
      key={key}
      className={className}
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.15 }}
    >
      {children}
    </motion.div>
  )
}

export default function SaveStatus({ dirty, saving, error, onRetry }) {
  return (
    <AnimatePresence mode="wait">
      {error
        ? fade('error', 'save-status save-status-error', (
          <>
            <i className="fi fi-rr-triangle-warning" aria-hidden="true" />
            <span>{error}</span>
            {onRetry && (
              <button type="button" className="save-status-retry" onClick={onRetry}>Reintentar</button>
            )}
          </>
        ))
        : dirty || saving
        ? fade('saving', 'save-status save-status-saving', (
          <>
            <i className="fi fi-rr-refresh spin-icon" aria-hidden="true" />
            <span>Guardando…</span>
          </>
        ))
        : fade('saved', 'save-status save-status-saved', (
          <>
            <i className="fi fi-rr-check" aria-hidden="true" />
            <span>Todos los cambios guardados</span>
          </>
        ))}
    </AnimatePresence>
  )
}
