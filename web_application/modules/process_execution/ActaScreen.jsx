import { useEffect, useState } from 'react'
import { apiFetch } from '../../api.js'
import NavBar from '../../components/NavBar.jsx'
import StepCounter from '../../components/StepCounter.jsx'
import PINInput from '../../components/PINInput.jsx'

const GENERATE_ERROR_MESSAGES = {
  incomplete_data: 'Faltan datos por completar en los pasos anteriores.',
  document_in_progress: 'Ya hay un acta en curso para este proceso.',
  stale_data: 'Los datos cambiaron, vuelve a intentarlo.',
}

const VIEWABLE_STATUSES = [1, 2, 5]

// Generar Acta and Aprobar both re-validate the client's document number against every other
// client's (the one place in the data a duplicate could still crash Aprobar's own DB write) --
// this is the only validation_error worth leaving the Acta tab for, since it's Información del
// cliente's field that actually needs fixing, not anything on this screen.
function duplicateDocumentMessage(err) {
  if (err?.code !== 'validation_error') return null
  const match = err.errors?.find((item) => item.path === 'client.client_document_number')
  return match?.message ?? null
}

// The 4th Levantamiento tab: generates the Acta de Visita, shows it with a clickable section
// Índice (built from doc.section_pages -- the backend tracks each section's real start
// page once the PDF is composed), and carries it through review -> Aprobar.
export default function ActaScreen({ instance, subprocessId, token, onBack, onSelectStep, historical = false }) {
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [version, setVersion] = useState(null)
  const [percent, setPercent] = useState(0)
  const [doc, setDocument] = useState(null)
  const [generating, setGenerating] = useState(false)
  const [pdfUrl, setPdfUrl] = useState('')
  const [activePage, setActivePage] = useState(null)
  const [approving, setApproving] = useState(false)
  const [pin, setPin] = useState('')
  const [approveError, setApproveError] = useState('')
  const [approvedDownloadUrl, setApprovedDownloadUrl] = useState('')

  async function refreshDocuments() {
    const page = await apiFetch(`/process-instances/${instance.process_instance_id}/documents`, { token })
    const current = page.items.find((item) => item.document_status_id !== 3) ?? page.items[page.items.length - 1] ?? null
    setDocument(current)
    return current
  }

  useEffect(() => {
    let cancelled = false
    Promise.all([
      refreshDocuments(),
      apiFetch(`/process-instances/${instance.process_instance_id}/data`, { token }),
    ])
      .then(([, data]) => {
        if (cancelled) return
        setVersion(data.version)
        setPercent(data.completion.percent)
      })
      .catch(() => { if (!cancelled) setError('No se pudo cargar el acta.') })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [instance.process_instance_id, token])

  // Polls while the worker renders the PDF.
  useEffect(() => {
    if (!doc || doc.document_status_id !== 0) return
    const id = setInterval(() => { refreshDocuments().catch(() => {}) }, 2000)
    return () => clearInterval(id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [doc?.document_id, doc?.document_status_id])

  // GENERATED -> IN_REVIEW happens the moment the responsible user looks at it.
  useEffect(() => {
    if (!doc || doc.document_status_id !== 1) return
    apiFetch(`/documents/${doc.document_id}/review`, { method: 'POST', token })
      .then(setDocument)
      .catch(() => {})
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [doc?.document_id, doc?.document_status_id])

  async function loadPage(startPage) {
    if (!doc) return
    const { url } = await apiFetch(`/documents/${doc.document_id}/file-url`, { token })
    setPdfUrl(`${url}#page=${startPage}`)
  }

  useEffect(() => {
    if (doc && VIEWABLE_STATUSES.includes(doc.document_status_id)) {
      loadPage(1).catch(() => setError('No se pudo cargar el PDF.'))
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [doc?.document_id, doc?.document_status_id])

  async function handleGenerate() {
    setError('')
    setGenerating(true)
    try {
      const created = await apiFetch(`/process-instances/${instance.process_instance_id}/documents`, {
        method: 'POST',
        token,
        body: { document_type_id: 0 },
        headers: { 'If-Match': `"${version}"` },
      })
      setDocument(created)
    } catch (err) {
      const duplicateMessage = duplicateDocumentMessage(err)
      if (duplicateMessage) {
        onSelectStep('cliente', duplicateMessage)
        return
      }
      setError(GENERATE_ERROR_MESSAGES[err.code] ?? 'No se pudo generar el acta.')
    } finally {
      setGenerating(false)
    }
  }

  async function handleModificar() {
    if (!window.confirm('¿Modificar los datos? Esto elimina el acta generada.')) return
    setError('')
    try {
      await apiFetch(`/documents/${doc.document_id}/return-to-edit`, { method: 'POST', token })
      setDocument(null)
      onSelectStep('cliente')
    } catch {
      setError('No se pudo volver a edición.')
    }
  }

  // Picks up the download link for an already-finalized doc reached any other way than just
  // having approved it (Historial, or navigating back into a completed instance's Acta tab) --
  // the approve response sets it directly, but that one-time value doesn't survive a reload.
  useEffect(() => {
    if (!doc || doc.document_status_id !== 5 || approvedDownloadUrl) return
    apiFetch(`/documents/${doc.document_id}/file-url?disposition=attachment`, { token })
      .then(({ url }) => setApprovedDownloadUrl(url))
      .catch(() => {})
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [doc?.document_id, doc?.document_status_id])

  useEffect(() => {
    if (pin.length !== 4) return
    let cancelled = false
    setApproveError('')
    apiFetch(`/documents/${doc.document_id}/approve`, { method: 'POST', token, body: { pin } })
      .then((result) => {
        if (cancelled) return
        setDocument(result.document)
        setApprovedDownloadUrl(result.download_url.url)
        setApproving(false)
        setPin('')
      })
      .catch((err) => {
        if (cancelled) return
        const duplicateMessage = duplicateDocumentMessage(err)
        if (duplicateMessage) {
          setApproving(false)
          setPin('')
          onSelectStep('cliente', duplicateMessage)
          return
        }
        setApproveError(err.code === 'wrong_pin' ? 'PIN incorrecto.' : 'No se pudo aprobar el acta.')
        setPin('')
      })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pin])

  if (loading) {
    return (
      <>
        <NavBar onBack={onBack} />
        <div className="screen-wide">
          <p className="text-body-small">Cargando…</p>
        </div>
      </>
    )
  }

  const status = doc?.document_status_id

  return (
    <>
      <NavBar onBack={onBack} />
      <div className="screen-xwide">
        <div className="data-header">
          <span className="text-heading data-header-process">{instance.process.name}</span>
          <span className="text-body text-muted">{instance.client.client_name || 'Desconocido'}</span>
        </div>

        {!historical && <StepCounter active="acta" onSelect={onSelectStep} />}

        {!doc && (
          <div className="acta-empty">
            {percent < 100 ? (
              <p className="text-body-small text-muted">Completa los pasos anteriores para generar el acta ({percent}% completo).</p>
            ) : (
              <button type="button" className="btn-primary" disabled={generating} onClick={handleGenerate}>
                {generating ? 'Generando…' : 'Generar Acta'}
              </button>
            )}
          </div>
        )}

        {status === 0 && <p className="text-body-small">Generando el acta…</p>}

        {status === 3 && (
          <div className="acta-empty">
            <p className="field-error">No se pudo generar el acta.</p>
            <button type="button" className="btn-primary" onClick={handleModificar}>Modificar</button>
          </div>
        )}

        {status != null && VIEWABLE_STATUSES.includes(status) && (
          <div className="acta-viewer">
            <div className="acta-pdf-pane">
              <span className="page-badge">Página 1 de {doc.page_count}</span>
              {pdfUrl && <iframe key={pdfUrl} className="acta-pdf-frame" src={pdfUrl} title="Acta de visita" />}
            </div>
            <div className="acta-index">
              <h3 className="text-body-small-bold">Índice</h3>
              {(doc.section_pages ?? []).map((section) => (
                <div key={section.key}>
                  <button
                    type="button"
                    className={`acta-index-item${section.start_page === activePage ? ' acta-index-item-active' : ''}`}
                    onClick={() => {
                      setActivePage(section.start_page)
                      loadPage(section.start_page).catch(() => setError('No se pudo cargar el PDF.'))
                    }}
                  >
                    <span className="acta-index-page">{section.start_page}</span> {section.label}
                  </button>
                  {(section.children ?? []).map((child) => (
                    <button
                      key={child.label}
                      type="button"
                      className={`acta-index-subitem${child.start_page === activePage ? ' acta-index-item-active' : ''}`}
                      onClick={() => {
                        setActivePage(child.start_page)
                        loadPage(child.start_page).catch(() => setError('No se pudo cargar el PDF.'))
                      }}
                    >
                      <span className="acta-index-page">{child.start_page}</span> {child.label}
                    </button>
                  ))}
                </div>
              ))}

              <div className="acta-index-actions">
                {status !== 5 && (
                  <button type="button" className="btn-secondary" onClick={handleModificar}>Modificar</button>
                )}
                {status === 2 && (
                  <button type="button" className="btn-primary" onClick={() => setApproving(true)}>Aprobar</button>
                )}
                {status === 5 && (
                  <p className="text-body-small">
                    Acta aprobada.{approvedDownloadUrl && (
                      <> <a className="text-body-link" href={approvedDownloadUrl}>Descargar</a></>
                    )}
                  </p>
                )}
              </div>
            </div>
          </div>
        )}

        {error && <p className="field-error">{error}</p>}
      </div>

      {approving && (
        // The overlay's own onClick only fires for a click on the backdrop itself (target ===
        // currentTarget) -- not stopPropagation on the card, so a click anywhere inside it still
        // bubbles up to PINInput's keepFocus listener instead of being swallowed here.
        <div
          className="modal-overlay"
          onClick={(event) => {
            if (event.target !== event.currentTarget) return
            setApproving(false)
            setPin('')
            setApproveError('')
          }}
        >
          <div className="modal-card">
            <h2 className="text-heading">Confirmar aprobación</h2>
            <p className="text-body-small">Introduce tu PIN para aprobar el acta.</p>
            <PINInput value={pin} onChange={setPin} size="s" keepFocus />
            {approveError && <p className="field-error">{approveError}</p>}
            <button type="button" className="text-body-link" onClick={() => { setApproving(false); setPin(''); setApproveError('') }}>
              Cancelar
            </button>
          </div>
        </div>
      )}
    </>
  )
}