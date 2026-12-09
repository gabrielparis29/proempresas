import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { apiFetch } from '../../api.js'
import Skeleton from '../../components/Skeleton.jsx'
import { collapseTransition, collapseVariants, revealProps } from '../../motion-presets.js'

const MONTHS = [
  'Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio',
  'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre',
]

function titleCase(value) {
  return value.charAt(0) + value.slice(1).toLowerCase()
}

// "Segismundo Lopez Martinez" -> "Segismundo M." -- first name plus the last word's initial,
// matching the brief, privacy-trimmed form the Historial list uses instead of the full name.
function shortClientName(fullName) {
  if (!fullName) return 'Desconocido'
  const parts = fullName.trim().split(/\s+/)
  if (parts.length < 2) return fullName
  return `${parts[0]} ${parts[parts.length - 1][0]}.`
}

function formatTime(iso) {
  return new Date(iso).toLocaleTimeString('es-CO', { hour: 'numeric', minute: '2-digit', hour12: true })
}

function formatDayLabel(iso) {
  const date = new Date(iso)
  const today = new Date()
  const yesterday = new Date(today)
  yesterday.setDate(today.getDate() - 1)
  const sameDay = (a, b) => a.toDateString() === b.toDateString()
  const rest = `${date.getDate()} de ${MONTHS[date.getMonth()]}`
  if (sameDay(date, today)) return `Hoy, ${rest}`
  if (sameDay(date, yesterday)) return `Ayer, ${rest}`
  return rest
}

export default function HistorialTab({ token, onViewActa }) {
  const [years, setYears] = useState([])
  const [selectedYear, setSelectedYear] = useState(null)
  const [selectedMonth, setSelectedMonth] = useState(null)
  const [searchInput, setSearchInput] = useState('')
  const [query, setQuery] = useState('')
  const [items, setItems] = useState([])
  const [nextCursor, setNextCursor] = useState(null)
  const [expanded, setExpanded] = useState(new Set())
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const monthRefs = useRef({})

  useEffect(() => {
    apiFetch('/history/years', { token })
      .then(({ items: yearsFound }) => {
        setYears(yearsFound)
        if (yearsFound.length > 0) {
          setSelectedYear(yearsFound[0])
          // Only when that most-recent year is this one -- a past year's history has no "current
          // month" of its own, so it starts showing every month instead.
          if (yearsFound[0] === new Date().getFullYear()) setSelectedMonth(new Date().getMonth() + 1)
        } else {
          setLoading(false)
        }
      })
      .catch(() => { setError('No se pudieron cargar los años.'); setLoading(false) })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token])

  // The carousel can start scrolled past the selected chip (the current month is usually near
  // the end) -- center it into view instead of leaving the user to drag it there themselves.
  useEffect(() => {
    if (selectedMonth == null) return
    monthRefs.current[selectedMonth]?.scrollIntoView({ block: 'nearest', inline: 'center' })
  }, [selectedYear, selectedMonth])

  useEffect(() => {
    const timeout = setTimeout(() => setQuery(searchInput), 300)
    return () => clearTimeout(timeout)
  }, [searchInput])

  useEffect(() => {
    if (selectedYear == null) return
    let cancelled = false
    setError('')
    setLoading(true)
    const params = new URLSearchParams()
    // A search looks across every year/month instead of just the selected one -- year/month
    // are both optional on the backend, so omitting them is enough.
    if (query) {
      params.set('q', query)
    } else {
      params.set('year', String(selectedYear))
      if (selectedMonth != null) params.set('month', String(selectedMonth))
    }
    apiFetch(`/history?${params}`, { token })
      .then(({ items: page, next_cursor }) => {
        if (cancelled) return
        setItems(page)
        setNextCursor(next_cursor)
        setExpanded(new Set(page[0] ? [page[0].process_instance_id] : []))
      })
      .catch(() => { if (!cancelled) setError('No se pudo cargar el historial.') })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedYear, selectedMonth, query, token])

  async function loadMore() {
    if (!nextCursor) return
    setLoadingMore(true)
    try {
      const params = new URLSearchParams({ cursor: nextCursor })
      if (query) {
        params.set('q', query)
      } else {
        params.set('year', String(selectedYear))
        if (selectedMonth != null) params.set('month', String(selectedMonth))
      }
      const { items: page, next_cursor } = await apiFetch(`/history?${params}`, { token })
      setItems((current) => [...current, ...page])
      setNextCursor(next_cursor)
    } catch {
      setError('No se pudo cargar más historial.')
    } finally {
      setLoadingMore(false)
    }
  }

  function toggle(id) {
    setExpanded((current) => {
      const next = new Set(current)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  return (
    <div className="historial">
      <div className="search-field">
        <i className="fi fi-rr-search" aria-hidden="true" />
        <input
          type="search"
          placeholder="Buscar"
          value={searchInput}
          onChange={(event) => setSearchInput(event.target.value)}
        />
      </div>

      {years.length > 0 && (
        <div className="historial-chips">
          {years.map((year) => (
            <button
              key={year}
              type="button"
              className={`historial-chip${year === selectedYear ? ' historial-chip-active' : ''}`}
              onClick={() => { setSelectedYear(year); setSelectedMonth(null) }}
            >
              {year}
            </button>
          ))}
        </div>
      )}

      {selectedYear != null && (
        <div className="historial-month-chips">
          {MONTHS.map((label, index) => (
            <button
              key={label}
              ref={(el) => { monthRefs.current[index + 1] = el }}
              type="button"
              className={`historial-month-chip${index + 1 === selectedMonth ? ' historial-chip-active' : ''}`}
              onClick={() => setSelectedMonth(index + 1 === selectedMonth ? null : index + 1)}
            >
              {label}
            </button>
          ))}
        </div>
      )}

      {error && <p className="field-error">{error}</p>}
      {loading && (
        <div className="skeleton-row">
          <Skeleton style={{ height: 48 }} />
          <Skeleton style={{ height: 48 }} />
          <Skeleton style={{ height: 48 }} />
        </div>
      )}

      {!loading && !error && years.length === 0 && (
        <p className="text-body-small text-muted">Aún no tienes historial.</p>
      )}

      {!loading && items.length === 0 && years.length > 0 && (
        <p className="text-body-small text-muted">Sin resultados para este período.</p>
      )}

      {!loading && items.map((item) => {
        const isOpen = expanded.has(item.process_instance_id)
        return (
          <motion.div key={item.process_instance_id} className="historial-entry" {...revealProps}>
            <button
              type="button"
              className={`historial-day-bar${isOpen ? ' historial-day-bar-open' : ''}`}
              onClick={() => toggle(item.process_instance_id)}
            >
              <span>{formatDayLabel(item.completed_at)}</span>
              <i className={`fi fi-rr-caret-right historial-day-caret${isOpen ? ' historial-day-caret-open' : ''}`} aria-hidden="true" />
            </button>
            <AnimatePresence initial={false}>
              {isOpen && (
                <motion.div
                  key="detail"
                  initial="collapsed"
                  animate="open"
                  exit="collapsed"
                  variants={collapseVariants}
                  transition={collapseTransition}
                  style={{ overflow: 'hidden' }}
                >
                  <div className="historial-detail">
                    <div className="historial-detail-header text-caption text-muted">
                      <span>Hora</span>
                      <span>Proceso</span>
                    </div>
                    <div className="historial-detail-row">
                      <span className="historial-detail-time">{formatTime(item.completed_at)}</span>
                      <span className="historial-detail-process">
                        {titleCase(item.process.name)} ({shortClientName(item.client.client_name)})
                      </span>
                      <button type="button" className="historial-view-button" onClick={() => onViewActa(item)} aria-label="Ver acta">
                        <i className="fi fi-rr-book" aria-hidden="true" />
                      </button>
                    </div>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>
        )
      })}

      {nextCursor && (
        <button type="button" className="btn-secondary" disabled={loadingMore} onClick={loadMore}>
          {loadingMore ? <><i className="fi fi-rr-refresh spin-icon" aria-hidden="true" /> Cargando…</> : 'Cargar más'}
        </button>
      )}
    </div>
  )
}
