import { useEffect, useRef, useState } from 'react'
import { apiFetch } from '../../api.js'
import { DOCUMENT_TYPES, documentNumberError } from '../../document_number.js'
import NavBar from '../../components/NavBar.jsx'
import TextField from '../../components/TextField.jsx'
import SelectField from '../../components/SelectField.jsx'
import DocumentNumberField from '../../components/DocumentNumberField.jsx'
import Label from '../../components/Label.jsx'
import FotoRapida from '../../components/FotoRapida.jsx'
import SaveStatus, { AUTOSAVE_DELAY_MS } from '../../components/SaveStatus.jsx'

const ACTIVITY_PHOTO_FILE_TYPE = 1

// instance (a PendingItem, from Reanudar) means this first contact already exists -- autosave
// then PATCHes the client instead of POSTing a new instance. A brand-new one is only actually
// created once there's something worth saving (canSave), and from then on instanceId carries it
// the same way instance.process_instance_id would have. Both stay editable for as long as the
// backend's data_locked rule allows (a document exists or the process is completed), same as the
// rest of this process's data.
export default function PrimerContactoScreen({ processId, token, instance, onBack }) {
  const [instanceId, setInstanceId] = useState(instance?.process_instance_id ?? null)
  const [uploadIds, setUploadIds] = useState([])
  const [existingPhotos, setExistingPhotos] = useState([])
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const savingRef = useRef(false)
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
    if (savingRef.current) return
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

  return (
    <>
      <NavBar onBack={onBack} />
      <div className="screen">
        <div className="screen-header">
          <i className="fi fi-rr-user-add" aria-hidden="true" />
          <h1 className="text-heading">Primer contacto</h1>
        </div>

        <TextField mandatory={false} label="Nombre" value={clientName} onChange={(event) => updateClientName(event.target.value)} />
        <SelectField
          label="Tipo Documento"
          value={userDocumentType}
          onChange={(event) => updateDocumentType(Number(event.target.value))}
          options={DOCUMENT_TYPES}
        />
        <DocumentNumberField
          mandatory={false}
          label="Número de identificación"
          documentType={userDocumentType}
          value={documentNumber}
          onChange={updateDocumentNumber}
          error={docError}
        />

        <div className="field">
          <Label mandatory={false}>Fotos de la actividad</Label>
          {existingPhotos.length > 0 && (
            <div className="foto-rapida">
              {existingPhotos.map((photo) => (
                <div key={photo.file_id} className="foto-rapida-item">
                  <img src={photo.url} alt="" className="foto-rapida-thumb" />
                  <button
                    type="button"
                    className="foto-rapida-remove"
                    onClick={() => handleDeletePhoto(photo.file_id)}
                    aria-label="Quitar foto"
                  >
                    <i className="fi fi-rr-cross-small" aria-hidden="true" />
                  </button>
                </div>
              ))}
            </div>
          )}
          <FotoRapida token={token} onChange={setUploadIds} />
        </div>

        <div className="action-zone">
          {canSave ? (
            <SaveStatus dirty={dirty || uploadIds.length > 0} saving={saving} error={error} onRetry={handleSave} />
          ) : (
            <p className="text-body-small text-muted">Diligencia nombre, documento o una foto para guardar.</p>
          )}
        </div>
      </div>
    </>
  )
}
