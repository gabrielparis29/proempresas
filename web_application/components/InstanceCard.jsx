// Red (0%) to green (100%) through yellow, for the desktop progress bar below.
function progressColor(percent) {
  const hue = Math.max(0, Math.min(100, percent)) * 1.2
  return `hsl(${hue}, 70%, 45%)`
}

// A Pendientes/Historial row: process symbol + name + delete, the client, and completion +
// Reanudar. onDelete is optional (Historial's finished visits can't be deleted); onResume/
// resumable are too (Historial has nothing to resume).
export default function InstanceCard({
  symbolNumber,
  processName,
  clientName,
  documentLabel,
  completionPercent,
  resumable,
  onResume,
  onDelete,
}) {
  return (
    <div className="instance-card">
      <div className="instance-card-row">
        <span className="process-symbol">{symbolNumber}</span>
        <span className="text-body-bold process-card-title instance-card-title">{processName}</span>
        {onDelete && (
          <button type="button" className="instance-card-delete" onClick={onDelete} aria-label="Eliminar">
            <i className="fi fi-rr-trash" aria-hidden="true" />
          </button>
        )}
      </div>

      <div className="divider" />

      <div className="instance-card-row">
        <span className="instance-card-avatar">
          <i className="fi fi-rr-user" aria-hidden="true" />
        </span>
        <div className="instance-card-client">
          <span className="text-body-bold instance-card-client-name">{clientName}</span>
          <span className="text-body-small text-muted instance-card-document-number">{documentLabel}</span>
        </div>
      </div>

      {onResume && (
        <>
          <div className="divider" />
          <div className="instance-card-row instance-card-row-end">
            <span className="instance-card-percent">{completionPercent}%</span>
            <div className="instance-card-progress" aria-hidden="true">
              <div
                className="instance-card-progress-fill"
                style={{ width: `${completionPercent}%`, background: progressColor(completionPercent) }}
              />
            </div>
            <button type="button" className="btn-primary" disabled={!resumable} onClick={onResume}>
              Reanudar
            </button>
          </div>
        </>
      )}
    </div>
  )
}
