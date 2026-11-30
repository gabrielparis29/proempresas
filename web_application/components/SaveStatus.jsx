// Replaces a Guardar button on an autosaving screen -- the only feedback that a change actually
// went through (or didn't), since there's no click to wait on anymore. dirty covers the debounce
// window before the request even goes out, so the indicator flips to "Guardando" the moment
// something changes, not just once the network call starts.
export const AUTOSAVE_DELAY_MS = 900

export default function SaveStatus({ dirty, saving, error, onRetry }) {
  if (error) {
    return (
      <div className="save-status save-status-error">
        <i className="fi fi-rr-triangle-warning" aria-hidden="true" />
        <span>{error}</span>
        {onRetry && (
          <button type="button" className="save-status-retry" onClick={onRetry}>Reintentar</button>
        )}
      </div>
    )
  }
  if (dirty || saving) {
    return (
      <div className="save-status save-status-saving">
        <i className="fi fi-rr-refresh save-status-spin" aria-hidden="true" />
        <span>Guardando…</span>
      </div>
    )
  }
  return (
    <div className="save-status save-status-saved">
      <i className="fi fi-rr-check" aria-hidden="true" />
      <span>Todos los cambios guardados</span>
    </div>
  )
}
