import { useEffect, useState } from 'react'
import { apiFetch } from '../../api.js'
import Skeleton from '../../components/Skeleton.jsx'

const SERVICES = [
  { key: 'api', label: 'API', icon: 'fi-rr-microchip' },
  { key: 'database', label: 'Base de datos', icon: 'fi-rr-database' },
  { key: 'storage', label: 'Almacenamiento', icon: 'fi-rr-cloud-check' },
  { key: 'email', label: 'Correo', icon: 'fi-rr-envelope' },
  { key: 'worker', label: 'Worker', icon: 'fi-rr-settings-sliders' },
]

function formatBytes(bytes) {
  if (bytes >= 1024 ** 3) return `${(bytes / 1024 ** 3).toFixed(1)} GB`
  if (bytes >= 1024 ** 2) return `${(bytes / 1024 ** 2).toFixed(1)} MB`
  return `${Math.max(1, Math.round(bytes / 1024))} KB`
}

// "hace 3 min" / "hace 2 h" -- coarse on purpose, this is a staleness hint, not a timestamp.
function formatAge(seconds) {
  if (seconds < 60) return 'hace un momento'
  if (seconds < 3600) return `hace ${Math.round(seconds / 60)} min`
  return `hace ${Math.round(seconds / 3600)} h`
}

export default function OperacionTab({ token }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    apiFetch('/admin/dashboard', { token })
      .then((dashboard) => { if (!cancelled) setData(dashboard) })
      .catch(() => { if (!cancelled) setError('No se pudo cargar la información.') })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [token])

  if (loading) {
    return (
      <div className="skeleton-row">
        <Skeleton className="skeleton-card" />
        <Skeleton className="skeleton-card" />
        <Skeleton className="skeleton-card" />
      </div>
    )
  }

  if (error) return <p className="field-error">{error}</p>

  const totalStorageBytes = data.storage.reduce((sum, row) => sum + row.bytes, 0)

  return (
    <div className="ops-dashboard">
      <div className="ops-status-row">
        {SERVICES.map((service) => {
          const up = data.services[service.key]
          return (
            <div key={service.key} className={`ops-status-chip ${up ? 'ops-status-up' : 'ops-status-down'}`}>
              <i className={`fi ${service.icon}`} aria-hidden="true" />
              <span>{service.label}</span>
              <span className="ops-status-dot" aria-hidden="true" />
            </div>
          )
        })}
      </div>

      <div className="ops-grid">
        <div className="ops-card">
          <p className="ops-card-title"><i className="fi fi-rr-list-check" aria-hidden="true" />Cola de trabajos</p>
          <div className="ops-stat-row">
            {/* "En cola" on purpose, not "Pendientes" -- that word already names the Pendientes tab
                (an executive's open processes), a different thing from a queued background job. */}
            <div className="ops-stat"><span className="ops-stat-label">En cola</span><span className="ops-stat-value">{data.jobs.pending}</span></div>
            <div className="ops-stat"><span className="ops-stat-label">En proceso</span><span className="ops-stat-value">{data.jobs.running}</span></div>
            <div className={`ops-stat${data.jobs.failed > 0 ? ' ops-stat-warning' : ''}`}>
              <span className="ops-stat-label">Fallidos</span><span className="ops-stat-value">{data.jobs.failed}</span>
            </div>
          </div>
          {data.jobs.oldest_pending_seconds != null && (
            <p className="text-caption text-muted">Pendiente más antiguo: {formatAge(data.jobs.oldest_pending_seconds)}</p>
          )}
        </div>

        <div className="ops-card">
          <p className="ops-card-title"><i className="fi fi-rr-shield-check" aria-hidden="true" />Seguridad</p>
          <div className="ops-stat-row">
            <div className={`ops-stat${data.security.locked_accounts.length > 0 ? ' ops-stat-warning' : ''}`}>
              <span className="ops-stat-label">Bloqueadas</span><span className="ops-stat-value">{data.security.locked_accounts.length}</span>
            </div>
            {/* "Active" here means seen in the last 30 min, not merely not-yet-expired -- a
                refresh token stays valid for 7 days, so that count alone reads as far too high
                to mean "in use right now". */}
            <div className="ops-stat"><span className="ops-stat-label">Sesiones activas</span><span className="ops-stat-value">{data.security.recently_active_sessions}</span></div>
            <div className="ops-stat"><span className="ops-stat-label">Administradores</span><span className="ops-stat-value">{data.security.admin_count}</span></div>
          </div>
          <p className="text-caption text-muted">Con sesión válida (hasta 7 días): {data.security.active_sessions}</p>
          {data.security.locked_accounts.length > 0 && (
            <div className="ops-stat-list">
              {data.security.locked_accounts.map((account) => (
                <div key={account.user_id} className="ops-stat-list-row">
                  <span className="text-muted">{account.name}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="ops-card ops-card-wide">
          <p className="ops-card-title"><i className="fi fi-rr-briefcase" aria-hidden="true" />Procesos abiertos</p>
          <p className="ops-storage-total">{data.open_processes.reduce((sum, row) => sum + row.open_count, 0)}</p>
          <div className="ops-stat-list">
            {data.open_processes.map((row) => (
              <div key={row.user_id} className="ops-stat-list-row">
                <span className="text-muted">{row.name}</span>
                <span>{row.open_count}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="ops-card ops-card-wide">
          <p className="ops-card-title"><i className="fi fi-rr-cloud-check" aria-hidden="true" />Almacenamiento</p>
          <p className="ops-storage-total">{formatBytes(totalStorageBytes)}</p>
          <div className="ops-stat-list">
            {data.storage.map((row) => (
              <div key={row.file_type} className="ops-stat-list-row">
                <span className="text-muted">{row.file_type}</span>
                <span>{formatBytes(row.bytes)}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
