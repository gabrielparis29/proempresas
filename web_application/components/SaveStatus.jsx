import { AnimatePresence, motion } from 'motion/react'

// Replaces a Guardar button on an autosaving screen -- the only feedback that a change actually
// went through (or didn't), since there's no click to wait on anymore.
export const AUTOSAVE_DELAY_MS = 3000

// A finished upload is treated like leaving a field -- a clear "done with this" moment, worth
// saving right away rather than waiting out AUTOSAVE_DELAY_MS alongside typed fields. Still a
// short debounce rather than 0ms: FotoRapida reports a multi-file selection as a burst of
// onChange calls, one per photo as it finishes, not one call for the whole batch.
export const UPLOAD_SAVE_DELAY_MS = 300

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
        : saving
        ? fade('saving', 'save-status save-status-saving', (
          <>
            <span className="spinner" aria-hidden="true" />
            <span>Guardando…</span>
          </>
        ))
        : dirty
        ? fade('dirty', 'save-status save-status-dirty', (
          <>
            <i className="fi fi-rr-clock" aria-hidden="true" />
            <span>Cambios sin guardar</span>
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
