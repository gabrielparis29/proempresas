import { useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { apiFetch, getViewport } from '../../api.js'
import { formatDocumentNumber, unknownDocumentLabel } from '../../document_number.js'
import { clearInstanceNav } from '../../instance_nav.js'
import NavBar from '../../components/NavBar.jsx'
import SideMenu from '../../components/SideMenu.jsx'
import TabBar from '../../components/TabBar.jsx'
import ProcessCard from '../../components/ProcessCard.jsx'
import InstanceCard from '../../components/InstanceCard.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import { revealProps } from '../../motion-presets.js'
import HistorialTab from './HistorialTab.jsx'
import OperacionTab from './OperacionTab.jsx'

// The processes with an existing screen to jump to -- matched by name since nothing else
// in a ProcessSummary identifies them. Everything else in Crear is display-only for now.
const CREAR_USUARIO = 'CREAR USUARIO'
const LEVANTAMIENTO = 'LEVANTAMIENTO'

const BASE_TABS = [
  { key: 'crear', label: 'Crear', icon: 'fi-rr-plus-small' },
  { key: 'pendientes', label: 'Pendientes', icon: 'fi-rr-star' },
  { key: 'historial', label: 'Historial', icon: 'fi-rr-layers' },
]

const OPERACION_TAB = { key: 'operacion', label: 'Operación', icon: 'fi-rr-shield-check' }

const EMPTY_MESSAGES = {
  crear: 'No tienes procesos disponibles para crear.',
  pendientes: 'No tienes procesos pendientes.',
}

// Crear tab only: ?creatable=true already restricts this to the caller's tier -- each creatable
// process is still fetched in full for its first subprocess_id, which Levantamiento's own
// desktop-direct creation needs to jump straight into Información del cliente (see
// onCreateLevantamiento below). The list is short, so one request per item is cheap; this also
// means a process that opens up to desktop later needs no frontend change.
async function fetchCreatableProcesses(token, tierCode) {
  const { items } = await apiFetch('/processes?creatable=true', { token })
  const ownTier = items.filter((process) => process.first_tier_required_code === tierCode)
  return Promise.all(ownTier.map((process) => apiFetch(`/processes/${process.process_id}`, { token })))
}

export default function HomeScreen({ session, onLogout, onCreateUser, onPrimerContacto, onInformacionCliente, onCreateLevantamiento, onViewActa }) {
  const [viewport, setViewport] = useState(getViewport())
  // Pendientes is always where this screen opens -- on a reload and on every return from
  // elsewhere in the app (Home remounts fresh each time), never whichever tab was last open.
  const [activeTab, setActiveTab] = useState('pendientes')
  const [menuOpen, setMenuOpen] = useState(false)
  const [searchInput, setSearchInput] = useState('')
  const [query, setQuery] = useState('')
  // data.tab records which tab data.items actually belongs to. A plain !loading guard isn't
  // enough on its own: between a tab switch and its fetch resolving, the previous tab's items
  // would still render under the new tab's field mapping for one frame. Gating on
  // data.tab === activeTab instead closes that regardless of what caused activeTab to change.
  const [data, setData] = useState({ tab: 'crear', items: [] })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [resumingId, setResumingId] = useState(null)

  // Operación shows on both viewports (it's a status check, not a form someone fills from
  // a phone) -- Administrador-only, same tier that creates users.
  const tabs = session.user.tier.tier_code === 0 ? [...BASE_TABS, OPERACION_TAB] : BASE_TABS

  useEffect(() => {
    function onResize() {
      setViewport(getViewport())
    }
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }, [])

  // Debounces the Buscar box so Pendientes isn't refetched on every keystroke.
  useEffect(() => {
    const timeout = setTimeout(() => setQuery(searchInput), 300)
    return () => clearTimeout(timeout)
  }, [searchInput])

  useEffect(() => {
    // Historial and Operación each manage their own fetching in their own tab component.
    if (activeTab === 'historial' || activeTab === 'operacion') return
    let cancelled = false
    setError('')
    setActionError('')
    setLoading(true)
    const token = session.access_token
    const request =
      activeTab === 'crear'
        ? fetchCreatableProcesses(token, session.user.tier.tier_code)
        : apiFetch(`/process-instances?status=0&q=${encodeURIComponent(query)}`, { token }).then((response) => response.items)
    request
      .then((items) => {
        if (!cancelled) setData({ tab: activeTab, items })
      })
      .catch(() => {
        if (!cancelled) setError('No se pudo cargar la información.')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [activeTab, query, session.access_token, session.user.tier.tier_code])

  async function handleDelete(item) {
    if (!window.confirm('¿Eliminar esta visita? Esta acción no se puede deshacer.')) return
    setActionError('')
    try {
      await apiFetch(`/process-instances/${item.process_instance_id}`, { method: 'DELETE', token: session.access_token })
      clearInstanceNav(item.process_instance_id)
      setData((current) => ({
        ...current,
        items: current.items.filter((row) => row.process_instance_id !== item.process_instance_id),
      }))
    } catch {
      setActionError('No se pudo eliminar la visita.')
    }
  }

  // Reanudar's own viewport decides where it goes -- phone reopens Primer contacto; desktop
  // opens Información Cliente (the info_inputs screen). Both call POST .../resume first: on
  // desktop that's what locks first_contact against phone (process_instances.py), and it also
  // hands back the subprocess_id the data-entry PATCH route needs. This whole branch is specific
  // to LEVANTAMIENTO's current first_contact/info_inputs split, not a generic pattern -- a future
  // process with its own steps would need its own routing here, not a reuse of this one.
  async function handleResume(item) {
    setActionError('')
    setResumingId(item.process_instance_id)
    try {
      const response = await apiFetch(`/process-instances/${item.process_instance_id}/resume`, {
        method: 'POST',
        token: session.access_token,
      })
      if (getViewport() === 'desktop') {
        onInformacionCliente(item, response.subprocess.subprocess_id)
      } else {
        onPrimerContacto(item.process.process_id, item)
      }
    } catch (err) {
      setActionError(
        err.code === 'viewport_rule'
          ? 'Esta visita ya está siendo continuada desde el escritorio.'
          : 'No se pudo reanudar la visita.',
      )
      setResumingId(null)
    }
  }

  const tabReady = !loading && data.tab === activeTab
  const selfManagedTab = activeTab === 'historial' || activeTab === 'operacion'
  // Desktop shows a progress bar per card, so the highest ones read better sorted to the top --
  // phone keeps the API's own order since it still shows the plain percent badge.
  const pendientesItems =
    viewport === 'desktop' ? [...data.items].sort((a, b) => b.completion_percent - a.completion_percent) : data.items

  // Rendered twice: once inline with the tab bar (desktop only, see .search-field-tab-row) and
  // once standalone below it (phone, unchanged) -- CSS shows whichever matches the viewport.
  const searchField = (className) => (
    <div className={`search-field ${className}`}>
      <i className="fi fi-rr-search" aria-hidden="true" />
      <input
        type="search"
        placeholder="Buscar"
        value={searchInput}
        onChange={(event) => setSearchInput(event.target.value)}
      />
    </div>
  )

  return (
    <>
      <div className="sticky-top-mobile">
        <NavBar onMenuClick={() => setMenuOpen(true)} />
        <div className="tab-bar-row">
          <TabBar
            tabs={tabs}
            active={activeTab}
            onChange={(key) => {
              // Without this, the tab switches before its fetch resolves and briefly re-renders
              // the previous tab's items under the new tab's field mapping (e.g. a ProcessSummary
              // read as a PendingItem) -- setLoading synchronously here, in the same batch as
              // setActiveTab, so that render is skipped instead of crashing.
              setLoading(true)
              setActiveTab(key)
            }}
          />
          {activeTab === 'pendientes' && searchField('search-field-tab-row')}
        </div>
      </div>
      <SideMenu open={menuOpen} user={session.user} onClose={() => setMenuOpen(false)} onLogout={onLogout} />
      <div className="screen-wide">
        {activeTab === 'pendientes' && searchField('search-field-standalone')}

        {!selfManagedTab && error && <p className="field-error">{error}</p>}
        {actionError && <p className="field-error">{actionError}</p>}
        {!selfManagedTab && loading && (
          <div className="skeleton-row">
            <Skeleton className="skeleton-card" />
            <Skeleton className="skeleton-card" />
            <Skeleton className="skeleton-card" />
          </div>
        )}

        {tabReady && !selfManagedTab && !error && data.items.length === 0 && (
          <div className={`screen-wide tall`}>
            <p className="text-body-small text-muted">{EMPTY_MESSAGES[activeTab]}</p>
          </div>
        )}

        {tabReady && activeTab === 'crear' &&
          data.items.map((process) => (
            <motion.div key={process.process_id} {...revealProps}>
              <ProcessCard
                symbolIcon="fi-rr-plus-small"
                title={process.name}
                subtitle={process.description}
                onClick={
                  process.name === CREAR_USUARIO ? onCreateUser :
                    // Phone still starts at Primer contacto, same as always; desktop skips it and
                    // opens Información del cliente directly (see onCreateLevantamiento in app.jsx).
                    process.name === LEVANTAMIENTO ? (
                      viewport === 'desktop'
                        ? () => onCreateLevantamiento(process.process_id, process.name, process.subprocesses[0].subprocess_id)
                        : () => onPrimerContacto(process.process_id)
                    ) :
                      undefined
                }
              />
            </motion.div>
          ))}

        {tabReady && activeTab === 'pendientes' && (
          <div className="instance-card-grid">
            <AnimatePresence>
              {pendientesItems.map((item, index) => (
                <motion.div
                  key={item.process_instance_id}
                  layout
                  {...revealProps}
                  exit={{ opacity: 0, scale: 0.95, transition: { duration: 0.15 } }}
                >
                  <InstanceCard
                    symbolNumber={index + 1}
                    processName={item.process.name}
                    clientName={item.client.client_name || 'Desconocido'}
                    documentLabel={
                      item.client.client_document_number
                        ? formatDocumentNumber(item.client.user_document_type, item.client.client_document_number)
                        : unknownDocumentLabel(item.client.user_document_type)
                    }
                    completionPercent={item.completion_percent}
                    resumable={item.resumable}
                    resuming={resumingId === item.process_instance_id}
                    onResume={() => handleResume(item)}
                    onDelete={() => handleDelete(item)}
                  />
                </motion.div>
              ))}
            </AnimatePresence>
          </div>
        )}

        {activeTab === 'historial' && <HistorialTab token={session.access_token} onViewActa={onViewActa} />}
        {activeTab === 'operacion' && <OperacionTab token={session.access_token} />}
      </div>
    </>
  )
}