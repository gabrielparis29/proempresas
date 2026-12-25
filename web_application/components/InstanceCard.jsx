import { useEffect, useState } from 'react'
import { progressGradient } from '../completion_color.js'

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
  resuming,
  onResume,
  onDelete,
}) {
  // Starts empty and fills in right after mount -- the Pendientes grid unmounts while its data
  // reloads (see HomeScreen's tabReady gate), so every reload mounts these fresh and replays it.
  // The double rAF lets the browser paint the 0% state first; without it the width could jump
  // straight to its target with nothing to transition from.
  const [filled, setFilled] = useState(false)
  useEffect(() => {
    let second
    const first = requestAnimationFrame(() => {
      second = requestAnimationFrame(() => setFilled(true))
    })
    return () => {
      cancelAnimationFrame(first)
      if (second) cancelAnimationFrame(second)
    }
  }, [])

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
                style={{ width: filled ? `${completionPercent}%` : '0%', background: progressGradient(completionPercent) }}
              />
            </div>
            <button type="button" className="btn-primary" disabled={!resumable || resuming} onClick={onResume}>
              {resuming ? <span className="spinner" aria-hidden="true" /> : 'Reanudar'}
            </button>
          </div>
        </>
      )}
    </div>
  )
}
