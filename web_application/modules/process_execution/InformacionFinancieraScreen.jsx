import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { apiFetch } from '../../api.js'
import { getOpenSections, setLastStep, setOpenSections } from '../../instance_nav.js'
import { findGenerarActaTarget } from '../../required_sections.js'
import SingleFileField from '../../components/SingleFileField.jsx'
import DropOverlay, { isXlsx, isImage, isPdf } from '../../components/DropOverlay.jsx'
import AccordionSection from '../../components/AccordionSection.jsx'
import FotoRapida from '../../components/FotoRapida.jsx'
import { UPLOAD_SAVE_DELAY_MS } from '../../components/SaveStatus.jsx'
import Skeleton from '../../components/Skeleton.jsx'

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

// Fetched for SingleFileField's eye-preview link/thumbnail. 8 is XLSX -- no "first page" to show
// a thumbnail for, but the download URL still lets its eye button open the file.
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
export default function InformacionFinancieraScreen({
  instance, subprocessId, token, onSelectStep, pendingHighlight,
  completionSections, onCompletionChange, generarActaRef, onSaveStatusChange, saveRef,
}) {
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const savingRef = useRef(false)
  // Set when a save is requested while one is already in flight, instead of just dropping it --
  // the in-flight call's own finally below retries once more through saveRef (the latest closure,
  // not this stale one) so the edit that caused the collision doesn't sit unsaved while dirty
  // still gets cleared by the call that beat it to the network.
  const pendingRetryRef = useRef(false)
  const [open, setOpen] = useState(() => getOpenSections(instance.process_instance_id, 'financiera') ?? { risk_bureau_queries: true })

  const [files, setFiles] = useState({ 5: null, 6: null, 8: null, 9: [] })
  const [newSingleUploadIds, setNewSingleUploadIds] = useState({ 5: null, 6: null, 8: null })
  const [newImageUploadIds, setNewImageUploadIds] = useState([])
  // Let a screen-wide drop (DropOverlay) feed a file straight into whichever of these is the one
  // (or, for Consulta Centrales De Riesgo, one of the two) relevant right now.
  const cedulaFileRef = useRef(null)
  const consultaFileRef = useRef(null)
  const financieraFileRef = useRef(null)
  const financieraPhotosRef = useRef(null)

  const dirty = newSingleUploadIds[5] || newSingleUploadIds[6] || newSingleUploadIds[8] || newImageUploadIds.length > 0

  async function refresh() {
    const [data, filesPage] = await Promise.all([
      apiFetch(`/process-instances/${instance.process_instance_id}/data`, { token }),
      apiFetch(`/process-instances/${instance.process_instance_id}/files`, { token }),
    ])
    onCompletionChange(data.completion.sections, data.completion.percent)
    const byType = groupFiles(filesPage.items)
    byType[9] = await Promise.all(byType[9].map((file) =>
      apiFetch(`/files/${file.file_id}/download-url`, { token }).then(({ url }) => ({ file_id: file.file_id, url, isPdf: file.file_format_id === 0 })),
    ))
    byType[5] = await withDownloadUrl(byType[5], token)
    byType[6] = await withDownloadUrl(byType[6], token)
    byType[8] = await withDownloadUrl(byType[8], token)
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

  // Only one of these 2 accordions is ever open at a time -- the precondition that lets a dropped
  // file (DropOverlay below) land unambiguously, since at most one open accordion ever has a file
  // field (Consulta Centrales De Riesgo has two of its own, handled with its own split drop zone).
  function toggleSection(key) {
    setOpen((current) => ({ [key]: !current[key] }))
  }

  // Generar Acta clicked before everything required is done: opens and briefly flashes the given
  // section, and leaves a momentary note when that's not the only thing still missing elsewhere.
  const [highlightedSection, setHighlightedSection] = useState(null)
  function highlightSection(key, moreLeft) {
    setOpen({ [key]: true })
    setHighlightedSection(key)
    if (moreLeft) setError('Hay más secciones pendientes por completar.')
    setTimeout(() => setHighlightedSection(null), 1600)
    if (moreLeft) setTimeout(() => setError((current) => (current === 'Hay más secciones pendientes por completar.' ? '' : current)), 4000)
  }

  // pendingHighlight: another screen sent the user here, with which section to open already
  // decided -- run it once, right after mount.
  useEffect(() => {
    if (pendingHighlight) highlightSection(pendingHighlight.section, pendingHighlight.moreLeft)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  function handleGenerarActaClick() {
    const target = findGenerarActaTarget(completionSections, false)
    if (!target) {
      onSelectStep('acta', undefined, true)
    } else if (target.step === 'financiera') {
      highlightSection(target.section, target.moreLeft)
    } else {
      onSelectStep(target.step, undefined, false, { section: target.section, moreLeft: target.moreLeft })
    }
  }

  // The header's own Generar Acta button lives in LevantamientoShell, which doesn't have access to
  // this screen's own completionSections/highlightSection -- handing it the latest handler through
  // a ref (instead of lifting all of that state too) is the smaller change.
  useLayoutEffect(() => {
    generarActaRef.current = handleGenerarActaClick
  })

  // The autosave status row (.action-zone) is owned by LevantamientoShell now -- same handoff as
  // Generar Acta above, since it reads this screen's own dirty/saving/error and retries through
  // this screen's own save.
  useLayoutEffect(() => {
    saveRef.current = handleSave
  })
  useEffect(() => {
    onSaveStatusChange({ dirty, saving, error })
  }, [dirty, saving, error, onSaveStatusChange])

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
    if (savingRef.current) {
      pendingRetryRef.current = true
      return
    }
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
      if (pendingRetryRef.current) {
        pendingRetryRef.current = false
        if (unsavedRef.current) saveRef.current?.()
      }
    }
  }

  // Autosaves a short pause after the last staged file instead of waiting for a Guardar click --
  // UPLOAD_SAVE_DELAY_MS, not the longer AUTOSAVE_DELAY_MS typed fields get elsewhere, since every
  // save on this screen is already a finished-upload save (it has no typed fields at all -- see
  // the comment on `dirty` above). This only schedules the attempt -- handleSave's own savingRef
  // guard is what actually keeps two overlapping saves from racing each other; gating the
  // schedule itself on `saving` would instead retry a failed save forever, since with nothing
  // about the data having changed, it would just fail the same way every time.
  useEffect(() => {
    if (!dirty) return
    const timeout = setTimeout(() => { handleSave() }, UPLOAD_SAVE_DELAY_MS)
    return () => clearTimeout(timeout)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [newSingleUploadIds, newImageUploadIds, dirty])

  // Best-effort save the moment this tab stops being the visible one -- see the same listener in
  // InformacionClienteScreen for the full reasoning (switching tabs/apps, minimizing, and,
  // less reliably, closing the tab or browser outright).
  const unsavedRef = useRef(false)
  unsavedRef.current = dirty
  useEffect(() => {
    function saveIfUnsaved() {
      if (unsavedRef.current) saveRef.current?.()
    }
    function handleVisibilityChange() {
      if (document.visibilityState === 'hidden') saveIfUnsaved()
    }
    document.addEventListener('visibilitychange', handleVisibilityChange)
    window.addEventListener('pagehide', saveIfUnsaved)
    return () => {
      document.removeEventListener('visibilitychange', handleVisibilityChange)
      window.removeEventListener('pagehide', saveIfUnsaved)
    }
  }, [saveRef])

  if (loading) {
    return (
      <div className="subtabs-container">
        <Skeleton className="skeleton-line" style={{ width: '40%', height: 32 }} />
        <div className="skeleton-row">
          <Skeleton style={{ height: 40, maxWidth: 420 }} />
          <Skeleton className="skeleton-card" />
          <Skeleton className="skeleton-card" />
          <Skeleton className="skeleton-card" />
        </div>
      </div>
    )
  }

  // What a file dropped anywhere on the screen should land on, if anything -- exactly the one
  // open accordion's own file field(s), since toggleSection above never leaves more than one open.
  // Consulta Centrales De Riesgo has two of its own (Cédula + Autorización, Consulta), split left
  // and right (their own labelled box each) so a drop never lands on the wrong one.
  // Información Financiera pairs an XLSX field with a photo gallery -- told apart by the dragged
  // file's own type, not by making the person choose between them.
  const dropTargets = open.risk_bureau_queries
    ? [
        {
          key: 'cedula',
          label: 'Cédula + Autorización',
          onDrop: (files) => cedulaFileRef.current?.acceptFile(files[0]),
        },
        {
          key: 'consulta',
          label: 'Consulta',
          onDrop: (files) => consultaFileRef.current?.acceptFile(files[0]),
        },
      ]
    : open.financial_information
    ? [
        {
          key: 'financial_information',
          label: 'Información Financiera',
          accept: isXlsx,
          onDrop: (files) => financieraFileRef.current?.acceptFile(files[0]),
        },
        {
          key: 'financial_photos',
          label: 'Fotos Información Financiera',
          accept: (type) => isImage(type) || isPdf(type),
          onDrop: (files) => financieraPhotosRef.current?.acceptFiles(files),
        },
      ]
    : []

  return (
    <>
      <DropOverlay targets={dropTargets} />
      <div className="subtabs-container">
        <AccordionSection
          title="Consulta Centrales De Riesgo"
          complete={!!completionSections.risk_bureau_queries}
          progress={[(files[5] ? 1 : 0) + (files[6] ? 1 : 0), 2]}
          open={!!open.risk_bureau_queries}
          onToggle={() => toggleSection('risk_bureau_queries')}
          highlighted={highlightedSection === 'risk_bureau_queries'}
        >
          <div className="field-grid">
            <SingleFileField
              ref={cedulaFileRef}
              label="Cédula + Autorización"
              mandatory
              token={token}
              fileTypeId={5}
              accept="application/pdf"
              contentType="application/pdf"
              existingFile={files[5]}
              onChange={(uploadId) => setNewSingleUploadIds((current) => ({ ...current, 5: uploadId }))}
              onDelete={() => handleDeleteSingleFile(5)}
            />
            <SingleFileField
              ref={consultaFileRef}
              label="Consulta"
              mandatory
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
          highlighted={highlightedSection === 'financial_information'}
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
              ref={financieraFileRef}
              label="Información Financiera"
              mandatory
              token={token}
              fileTypeId={8}
              accept=".xlsx"
              contentType={XLSX_CONTENT_TYPE}
              existingFile={files[8]}
              onChange={(uploadId) => setNewSingleUploadIds((current) => ({ ...current, 8: uploadId }))}
              onDelete={() => handleDeleteSingleFile(8)}
            />
          </div>
          <p className="text-body-small text-muted">Fotos probatorias (Opcional)</p>
          <FotoRapida
            ref={financieraPhotosRef}
            key={files[9].length}
            token={token}
            fileTypeId={9}
            acceptPdf
            onChange={setNewImageUploadIds}
            existingPhotos={files[9]}
            onDeleteExisting={handleDeletePhoto}
          />
        </AccordionSection>
      </div>
    </>
  )
}