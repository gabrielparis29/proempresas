import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { apiFetch } from '../../api.js'
import { DOCUMENT_TYPES, documentNumberError } from '../../document_number.js'
import { titleCase } from '../../text_format.js'
import NavBar from '../../components/NavBar.jsx'
import BackButton from '../../components/BackButton.jsx'
import TextField from '../../components/TextField.jsx'
import SelectField from '../../components/SelectField.jsx'
import DocumentNumberField from '../../components/DocumentNumberField.jsx'
import Label from '../../components/Label.jsx'
import FotoRapida from '../../components/FotoRapida.jsx'
import SaveStatus, { AUTOSAVE_DELAY_MS, UPLOAD_SAVE_DELAY_MS } from '../../components/SaveStatus.jsx'

const ACTIVITY_PHOTO_FILE_TYPE = 1

// instance (a PendingItem, from Reanudar) means this first contact already exists -- autosave
// then PATCHes the client instead of POSTing a new instance. A brand-new one is only actually
// created once there's something worth saving (canSave), and from then on instanceId carries it
// the same way instance.process_instance_id would have. Both stay editable for as long as the
// backend's data_locked rule allows (a document exists or the process is completed), same as the
// rest of this process's data.
export default function PrimerContactoScreen({ processId, token, instance, onBack, onHome }) {
  const [instanceId, setInstanceId] = useState(instance?.process_instance_id ?? null)
  const [uploadIds, setUploadIds] = useState([])
  const [existingPhotos, setExistingPhotos] = useState([])
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const savingRef = useRef(false)
  // Set when a save is requested while one is already in flight, instead of just dropping it --
  // the in-flight call's own finally below retries once more through saveLatestRef (the latest
  // closure, not this stale one) so the edit that caused the collision doesn't sit unsaved while
  // dirty still gets cleared by the call that beat it to the network.
  const pendingRetryRef = useRef(false)
  const [dirty, setDirty] = useState(false)

  useEffect(() => {
    if (!instanceId) return
    let cancelled = false
    apiFetch(`/process-instances/${instanceId}/files?file_type_id=${ACTIVITY_PHOTO_FILE_TYPE}`, { token })
      .then(({ items }) => Promise.all(items.map((file) =>
        apiFetch(`/files/${file.file_id}/download-url`, { token }).then(({ url }) => ({ file_id: file.file_id, url })),
      )))
      .then((photos) => { if (!cancelled) setExistingPhotos(photos) })
      .catch(() => { if (!cancelled) setError('No se pudieron cargar las fotos guardadas.') })
    return () => { cancelled = true }
  }, [instanceId, token])

  const [clientName, setClientName] = useState(instance?.client.client_name ?? '')
  const [userDocumentType, setUserDocumentType] = useState(instance?.client.user_document_type ?? 1)
  const [documentNumber, setDocumentNumber] = useState(instance?.client.client_document_number ?? '')

  const docError = documentNumberError(userDocumentType, documentNumber)
  // The rest is recollected later on desktop -- one of name, document or a photo is enough to
  // save a visit, not all three.
  const hasPhoto = uploadIds.length > 0 || existingPhotos.length > 0
  const canSave = (clientName.trim() || documentNumber || hasPhoto) && !docError

  function updateClientName(value) {
    setClientName(value)
    setDirty(true)
  }

  function updateDocumentType(value) {
    setUserDocumentType(value)
    setDirty(true)
  }

  function updateDocumentNumber(value) {
    setDocumentNumber(value)
    setDirty(true)
  }

  async function handleDeletePhoto(fileId) {
    if (!window.confirm('¿Eliminar esta foto? Esta acción no se puede deshacer.')) return
    try {
      await apiFetch(`/process-instances/${instanceId}/files/${fileId}`, { method: 'DELETE', token })
      setExistingPhotos((current) => current.filter((photo) => photo.file_id !== fileId))
    } catch {
      setError('No se pudo eliminar la foto.')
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
      const client = {
        client_name: clientName.trim(),
        user_document_type: userDocumentType,
        client_document_number: documentNumber,
      }
      let id = instanceId
      if (id) {
        await apiFetch(`/process-instances/${id}/client`, { method: 'PATCH', token, body: client })
        for (const uploadId of uploadIds) {
          await apiFetch(`/process-instances/${id}/files`, {
            method: 'POST',
            token,
            body: { upload_id: uploadId, file_type_id: ACTIVITY_PHOTO_FILE_TYPE },
          })
        }
      } else {
        const created = await apiFetch('/process-instances', {
          method: 'POST',
          token,
          body: { process_id: processId, client, upload_ids: uploadIds },
        })
        id = created.process_instance_id
        setInstanceId(id)
      }
      if (uploadIds.length > 0) {
        const { items } = await apiFetch(`/process-instances/${id}/files?file_type_id=${ACTIVITY_PHOTO_FILE_TYPE}`, { token })
        const photos = await Promise.all(items.map((file) =>
          apiFetch(`/files/${file.file_id}/download-url`, { token }).then(({ url }) => ({ file_id: file.file_id, url })),
        ))
        setExistingPhotos(photos)
        setUploadIds([])
      }
      setDirty(false)
    } catch (err) {
      if (err.code === 'client_exists') {
        setError(
          err.process_instance_id
            ? 'Este cliente ya tiene una visita en curso.'
            : 'Ya existe un cliente con este número de documento.',
        )
      } else if (err.code === 'validation_error') {
        setError(err.errors?.[0]?.message ?? 'Hay datos inválidos.')
      } else if (err.code === 'viewport_rule') {
        setError('Primer contacto solo está disponible desde el teléfono.')
      } else if (err.code === 'data_locked') {
        setError('Ya no se puede modificar: el proceso tiene un documento o está completado.')
      } else {
        setError('No se pudo guardar el contacto.')
      }
    } finally {
      setSaving(false)
      savingRef.current = false
      if (pendingRetryRef.current) {
        pendingRetryRef.current = false
        if (unsavedRef.current) saveLatestRef.current?.()
      }
    }
  }

  // Autosaves a short pause after the last change instead of waiting for a Guardar click -- the
  // very first one creates the instance; every one after that just PATCHes it. A freshly staged
  // photo counts as its own reason to save even though FotoRapida's onChange doesn't mark `dirty`
  // -- it also fires once on mount with an empty list, which would otherwise autosave nothing the
  // moment the screen opens. This only schedules the attempt -- handleSave's own savingRef guard
  // is what actually keeps a slow create from ever racing a second one into existence; gating the
  // schedule itself on `saving` would instead retry a failed save forever, since with nothing
  // about the data having changed, it would just fail the same way every time.
  useEffect(() => {
    if ((!dirty && uploadIds.length === 0) || !canSave) return
    const timeout = setTimeout(() => { handleSave() }, AUTOSAVE_DELAY_MS)
    return () => clearTimeout(timeout)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clientName, userDocumentType, documentNumber, uploadIds, dirty, canSave])

  // A finished upload is its own "I'm done with this" moment, same as leaving a field -- saves on
  // UPLOAD_SAVE_DELAY_MS instead of waiting out the rest of AUTOSAVE_DELAY_MS alongside typed
  // fields. Skips the mount-time run (FotoRapida's onChange firing once with an empty list, same
  // reason the debounce effect above excludes that moment too).
  const uploadsMountedRef = useRef(false)
  useEffect(() => {
    if (!uploadsMountedRef.current) {
      uploadsMountedRef.current = true
      return
    }
    if (uploadIds.length === 0 || !canSave) return
    const timeout = setTimeout(() => { handleSave() }, UPLOAD_SAVE_DELAY_MS)
    return () => clearTimeout(timeout)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [uploadIds])

  // Leaving a field is as clear a "done with this edit" signal as leaving the screen entirely --
  // saves right away instead of waiting out AUTOSAVE_DELAY_MS. React's onBlur bubbles (it's
  // synthesized from focusout, unlike the native non-bubbling blur event), so this one handler on
  // the form's own root catches it leaving any field inside.
  function handleBlur() {
    if (dirty && canSave) handleSave()
  }

  // Leaving the screen mid-edit (Back or Home) is the one other screen in this process that
  // doesn't already flush a pending save first -- LevantamientoShell does this same thing for the
  // other three, through a ref since it's a separate component; this one's simpler, it's its own
  // handleSave already.
  function handleBack() {
    if ((dirty || uploadIds.length > 0) && canSave) handleSave()
    onBack()
  }
  function handleHome() {
    if ((dirty || uploadIds.length > 0) && canSave) handleSave()
    onHome()
  }

  // Always-current handleSave/"is there anything unsaved" for the visibility listener below --
  // see InformacionClienteScreen's own version of this for the full reasoning (switching tabs/
  // apps, minimizing, and, less reliably, closing the tab or browser outright).
  const saveLatestRef = useRef(null)
  useLayoutEffect(() => {
    saveLatestRef.current = handleSave
  })
  const unsavedRef = useRef(false)
  unsavedRef.current = (dirty || uploadIds.length > 0) && canSave
  useEffect(() => {
    function saveIfUnsaved() {
      if (unsavedRef.current) saveLatestRef.current?.()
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
  }, [])

  return (
    <div className="primer-contacto-page">
      <NavBar onHome={handleHome} />
      <div className="screen primer-contacto-screen" onBlur={handleBlur}>
        <div className="screen-header">
          <BackButton onBack={handleBack} />
          <i className="fi fi-rr-user-add" aria-hidden="true" />
          <h1 className="text-heading">Primer contacto</h1>
        </div>

        <TextField mandatory={false} label="Nombre" placeholder="Nombre completo" value={clientName} onChange={(event) => updateClientName(titleCase(event.target.value))} />
        <SelectField
          label="Tipo Documento"
          placeholder="Selecciona el tipo de documento"
          value={userDocumentType}
          onChange={(event) => updateDocumentType(Number(event.target.value))}
          options={DOCUMENT_TYPES}
        />
        <DocumentNumberField
          mandatory={false}
          label="Número de identificación"
          placeholder="Número de identificación"
          documentType={userDocumentType}
          value={documentNumber}
          onChange={updateDocumentNumber}
          error={docError}
        />

        <div className="field primer-contacto-photos-field">
          <Label mandatory={false}>Fotos de la actividad</Label>
          <FotoRapida
            key={existingPhotos.length}
            token={token}
            onChange={setUploadIds}
            existingPhotos={existingPhotos}
            onDeleteExisting={handleDeletePhoto}
            fillHeight
          />
        </div>

        <div className="action-zone">
          {canSave ? (
            <SaveStatus dirty={dirty || uploadIds.length > 0} saving={saving} error={error} onRetry={handleSave} />
          ) : (
            <p className="text-body-small text-muted">Diligencia nombre, documento o una foto para guardar.</p>
          )}
        </div>
      </div>
    </div>
  )
}
