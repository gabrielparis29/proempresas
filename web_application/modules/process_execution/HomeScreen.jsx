import { useEffect, useState } from 'react'
import { apiFetch, getViewport } from '../../api.js'
import NavBar from '../../components/NavBar.jsx'
import TabBar from '../../components/TabBar.jsx'
import ProcessCard from '../../components/ProcessCard.jsx'

// The one process with an existing screen to jump to -- matched by name since nothing else
// in a ProcessSummary identifies it. Everything else in Crear is display-only for now.
const CREAR_USUARIO = 'CREAR USUARIO'
const LEVANTAMIENTO = "LEVANTAMIENTO"

const TABS = [
  { key: 'crear', label: 'Crear', icon: 'fi-rr-plus-small' },
  { key: 'pendientes', label: 'Pendientes', icon: 'fi-rr-star' },
  { key: 'historial', label: 'Historial', icon: 'fi-rr-layers' },
]

const EMPTY_MESSAGES = {
  crear: 'No tienes procesos disponibles para crear.',
  pendientes: 'No tienes procesos pendientes.',
  historial: 'Aún no tienes historial.',
}

// Crear tab only: ?creatable=true already restricts this to the caller's tier, but says
// nothing about viewport -- a process's own first subprocess can require phone (LEVANTAMIENTO
// does), so each creatable process is fetched in full to read its viewport_rules before
// deciding whether it belongs on the current viewport. The list is short, so one request per
// item is cheap; this also means a process that opens up to desktop later needs no frontend change.
async function fetchCreatableProcesses(token, tierCode, viewport) {
  const { items } = await apiFetch('/processes?creatable=true', { token })
  const ownTier = items.filter((process) => process.first_tier_required_code === tierCode)
  const detailed = await Promise.all(ownTier.map((process) => apiFetch(`/processes/${process.process_id}`, { token })))
  return detailed.filter((process) => {
    const rule = process.subprocesses[0]?.viewport_rules.code
    return rule !== 1 || viewport === 'phone'
  })
}

export default function HomeScreen({ session, onLogout, onCreateUser, onPrimerContacto }) {
  const [viewport, setViewport] = useState(getViewport())
  const [activeTab, setActiveTab] = useState('crear')
  // data.tab records which tab data.items actually belongs to. A plain !loading guard isn't
  // enough on its own: between a tab switch and its fetch resolving, the previous tab's items
  // would still render under the new tab's field mapping for one frame. Gating on
  // data.tab === activeTab instead closes that regardless of what caused activeTab to change.
  const [data, setData] = useState({ tab: 'crear', items: [] })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    function onResize() {
      setViewport(getViewport())
    }
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }, [])

  useEffect(() => {
    let cancelled = false
    setError('')
    setLoading(true)
    const token = session.access_token
    const request =
      activeTab === 'crear'
        ? fetchCreatableProcesses(token, session.user.tier.tier_code, viewport)
        : apiFetch(activeTab === 'pendientes' ? '/process-instances?status=0' : '/history', { token }).then(
            (response) => response.items,
          )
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
  }, [activeTab, viewport, session.access_token, session.user.tier.tier_code])

  const tabReady = !loading && data.tab === activeTab

  return (
    <>
      <NavBar onMenuClick={onLogout} />
      <TabBar
        tabs={TABS}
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
      <div className="screen">
        {error && <p className="field-error">{error}</p>}
        {loading && <p className="text-body-small">Cargando…</p>}

        {tabReady && !error && data.items.length === 0 && (
          <p className="text-body-small text-muted">{EMPTY_MESSAGES[activeTab]}</p>
        )}

        {tabReady && activeTab === 'crear' &&
          data.items.map((process) => (
            <ProcessCard
              key={process.process_id}
              symbolIcon="fi-rr-plus-small"
              title={process.name}
              subtitle={process.description}
              onClick={
                process.name === CREAR_USUARIO ? onCreateUser :
                process.name === LEVANTAMIENTO ? () => onPrimerContacto(process.process_id) :
                undefined
              }
            />
          ))}

        {tabReady && activeTab === 'pendientes' &&
          data.items.map((item, index) => (
            <ProcessCard
              key={item.process_instance_id}
              symbolNumber={index + 1}
              title={item.client.client_name}
              subtitle={`${item.process.name} · ${item.completion_percent}%`}
            />
          ))}

        {tabReady && activeTab === 'historial' &&
          data.items.map((item, index) => (
            <ProcessCard
              key={item.process_instance_id}
              symbolNumber={index + 1}
              title={item.client.client_name}
              subtitle={item.process.name}
            />
          ))}
      </div>
    </>
  )
}
