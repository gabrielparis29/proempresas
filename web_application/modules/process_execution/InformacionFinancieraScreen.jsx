import { useEffect, useRef, useState } from 'react'
import { apiFetch } from '../../api.js'
import { getOpenSections, setLastStep, setOpenSections } from '../../instance_nav.js'
import NavBar from '../../components/NavBar.jsx'
import SingleFileField from '../../components/SingleFileField.jsx'
import AccordionSection from '../../components/AccordionSection.jsx'
import StepCounter from '../../components/StepCounter.jsx'
import FotoRapida from '../../components/FotoRapida.jsx'
import SaveStatus, { AUTOSAVE_DELAY_MS } from '../../components/SaveStatus.jsx'

const XLSX_CONTENT_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

// Groups a /files listing the way this screen needs it: 5/6/8 (Consulta CR - Cédula +
// Autorización, Consulta CR, Información Financiera -- all one-slot per uploads.SINGLE_FILE_TYPES)
// as a single file or null, 9 (Fotos Información Financiera, optional, many) as an array.
function groupFiles(items) {
  const byType = { 5: null, 6: null, 8: null, 9: [] }
  for (const file of items) {
    if (file.file_type_id === 9) byType[9].push(file)
    else if (file.file_type_id in byType) byType[file.file_type_id] = file
  }
  return byType
}

// 5 and 6 are PDFs (Cédula + Autorización, Consulta) -- fetched for SingleFileField's preview.
// 8 is XLSX, which has no "first page" to preview, so it's left without a download URL.
async function withDownloadUrl(file, token) {
  if (!file) return null
  const { url } = await apiFetch(`/files/${file.file_id}/download-url`, { token })
  return { ...file, url }
}

// Información Financiera -- the third and last step-counter tab. Unlike the other two, neither
// of its sections has any JSON payload field (LevantamientoPatch has nothing for them):
// risk_bureau_queries and financial_information are both computed purely from file_counts
// (process_data_entries.compute_completion), so autosaving here only ever attaches staged
// uploads, never calls the data-entries PATCH route.
export default function InformacionFinancieraScreen({ instance, subprocessId, token, onBack, onSelectStep }) {
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const savingRef = useRef(false)
  const [open, setOpen] = useState(() => getOpenSections(instance.process_instance_id, 'financiera') ?? { risk_bureau_queries: true })
  const [completionSections, setCompletionSections] = useState({})
  const [completionPercent, setCompletionPercent] = useState(0)

  const [files, setFiles] = useState({ 5: null, 6: null, 8: null, 9: [] })
  const [newSingleUploadIds, setNewSingleUploadIds] = useState({ 5: null, 6: null, 8: null })
  const [newImageUploadIds, setNewImageUploadIds] = useState([])

  const dirty = newSingleUploadIds[5] || newSingleUploadIds[6] || newSingleUploadIds[8] || newImageUploadIds.length > 0

  async function refresh() {
    const [data, filesPage] = await Promise.all([
      apiFetch(`/process-instances/${instance.process_instance_id}/data`, { token }),
      apiFetch(`/process-instances/${instance.process_instance_id}/files`, { token }),
    ])
    setCompletionSections(data.completion.sections)
    setCompletionPercent(data.completion.percent)
    const byType = groupFiles(filesPage.items)
    byType[9] = await Promise.all(byType[9].map((file) =>
      apiFetch(`/files/${file.file_id}/download-url`, { token }).then(({ url }) => ({ file_id: file.file_id, url })),
    ))
    byType[5] = await withDownloadUrl(byType[5], token)
    byType[6] = await withDownloadUrl(byType[6], token)
    setFiles(byType)
  }

  useEffect(() => {
    let cancelled = false
    refresh()
      .catch(() => { if (!cancelled) setError('No se pudo cargar la información guardada.') })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [instance.process_instance_id, subprocessId, token])

  function toggleSection(key) {
    setOpen((current) => ({ ...current, [key]: !current[key] }))
  }

  // Remembers this instance's last-visited step and, on it, which accordion sections were open --
  // so reopening it from Pendientes lands exactly where it was left, per instance.
  useEffect(() => {
    setLastStep(instance.process_instance_id, 'financiera')
  }, [instance.process_instance_id])

  useEffect(() => {
    setOpenSections(instance.process_instance_id, 'financiera', open)
  }, [instance.process_instance_id, open])

  async function handleDeletePhoto(fileId) {
    if (!window.confirm('¿Eliminar esta foto? Esta acción no se puede deshacer.')) return
    try {
      await apiFetch(`/process-instances/${instance.process_instance_id}/files/${fileId}`, { method: 'DELETE', token })
      await refresh()
    } catch {
      setError('No se pudo eliminar la foto.')
    }
  }

  // SingleFileField already confirms with the user itself before calling this.
  async function handleDeleteSingleFile(fileType) {
    try {
      await apiFetch(`/process-instances/${instance.process_instance_id}/files/${files[fileType].file_id}`, { method: 'DELETE', token })
      await refresh()
    } catch {
      setError('No se pudo eliminar el archivo.')
    }
  }

  async function handleSave() {
    if (savingRef.current) return
    savingRef.current = true
    setError('')
    setSaving(true)
    try {
      const toAttach = [
        ...(newSingleUploadIds[5] ? [{ uploadId: newSingleUploadIds[5], fileTypeId: 5 }] : []),
        ...(newSingleUploadIds[6] ? [{ uploadId: newSingleUploadIds[6], fileTypeId: 6 }] : []),
        ...(newSingleUploadIds[8] ? [{ uploadId: newSingleUploadIds[8], fileTypeId: 8 }] : []),
        ...newImageUploadIds.map((uploadId) => ({ uploadId, fileTypeId: 9 })),
      ]
      for (const { uploadId, fileTypeId } of toAttach) {
        await apiFetch(`/process-instances/${instance.process_instance_id}/files`, {
          method: 'POST',
          token,
          body: { upload_id: uploadId, file_type_id: fileTypeId },
        })
      }
      await refresh()
      setNewSingleUploadIds({ 5: null, 6: null, 8: null })
      setNewImageUploadIds([])
    } catch (err) {
      setError(err.code === 'data_locked' ? 'Ya no se puede modificar: el proceso tiene un documento o está completado.' : 'No se pudo guardar la información.')
    } finally {
      setSaving(false)
      savingRef.current = false
    }
  }

  // Autosaves a short pause after the last staged file instead of waiting for a Guardar click.
  // This only schedules the attempt -- handleSave's own savingRef guard is what actually keeps
  // two overlapping saves from racing each other; gating the schedule itself on `saving` would
  // instead retry a failed save forever, since with nothing about the data having changed, it
  // would just fail the same way every time.
  useEffect(() => {
    if (!dirty) return
    const timeout = setTimeout(() => { handleSave() }, AUTOSAVE_DELAY_MS)
    return () => clearTimeout(timeout)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [newSingleUploadIds, newImageUploadIds, dirty])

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

  return (
    <>
      <NavBar onBack={onBack} />
      <div className="screen-wide">
        <div className="data-header">
          <div className="data-header-title">
            <span className="text-heading data-header-process">{instance.process.name}</span>
            <span className="text-body text-muted">{instance.client.client_name || 'Desconocido'}</span>
          </div>
          <div className="data-header-actions">
            <span className="text-body-small text-muted">{completionPercent}% completo</span>
            <button type="button" className="btn-primary" disabled={completionPercent < 100} onClick={() => onSelectStep('acta', undefined, true)}>
              Generar Acta
            </button>
          </div>
        </div>

        <StepCounter active="financiera" onSelect={onSelectStep} completionSections={completionSections} />

        <AccordionSection
          title="Consulta Centrales De Riesgo"
          complete={!!completionSections.risk_bureau_queries}
          progress={[(files[5] ? 1 : 0) + (files[6] ? 1 : 0), 2]}
          open={!!open.risk_bureau_queries}
          onToggle={() => toggleSection('risk_bureau_queries')}
        >
          <div className="field-grid">
            <SingleFileField
              label="Cédula + Autorización"
              token={token}
              fileTypeId={5}
              accept="application/pdf"
              contentType="application/pdf"
              existingFile={files[5]}
              onChange={(uploadId) => setNewSingleUploadIds((current) => ({ ...current, 5: uploadId }))}
              onDelete={() => handleDeleteSingleFile(5)}
            />
            <SingleFileField
              label="Consulta"
              token={token}
              fileTypeId={6}
              accept="application/pdf"
              contentType="application/pdf"
              existingFile={files[6]}
              onChange={(uploadId) => setNewSingleUploadIds((current) => ({ ...current, 6: uploadId }))}
              onDelete={() => handleDeleteSingleFile(6)}
            />
          </div>
        </AccordionSection>

        <AccordionSection
          title="Información Financiera"
          complete={!!completionSections.financial_information}
          progress={[files[8] ? 1 : 0, 1]}
          open={!!open.financial_information}
          onToggle={() => toggleSection('financial_information')}
        >
          <div className="warning-banner">
            <i className="fi fi-rr-info" aria-hidden="true" />
            <div>
              <p className="text-body-small"><strong>Este campo debe contener:</strong></p>
              <p className="text-body-small">Cualquier archivo Excel que contenga cálculos financieros del solicitante.</p>
              <p className="text-body-small"><strong>Sin proforma establecida.</strong></p>
            </div>
          </div>
          <div className="field-grid">
            <SingleFileField
              label="Información Financiera"
              token={token}
              fileTypeId={8}
              accept=".xlsx"
              contentType={XLSX_CONTENT_TYPE}
              existingFile={files[8]}
              onChange={(uploadId) => setNewSingleUploadIds((current) => ({ ...current, 8: uploadId }))}
              onDelete={() => handleDeleteSingleFile(8)}
            />
          </div>
          <p className="text-body-small text-muted">(Opcional) Fotos Información Financiera</p>
          <FotoRapida
            key={files[9].length}
            token={token}
            fileTypeId={9}
            onChange={setNewImageUploadIds}
            existingPhotos={files[9]}
            onDeleteExisting={handleDeletePhoto}
          />
        </AccordionSection>

        <div className="action-zone">
          <SaveStatus dirty={dirty} saving={saving} error={error} onRetry={handleSave} />
        </div>
      </div>
    </>
  )
}