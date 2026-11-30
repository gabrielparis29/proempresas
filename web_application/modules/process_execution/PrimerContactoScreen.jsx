import { useEffect, useState } from 'react'
import { apiFetch } from '../../api.js'
import { DOCUMENT_TYPES, documentNumberError } from '../../document_number.js'
import NavBar from '../../components/NavBar.jsx'
import TextField from '../../components/TextField.jsx'
import SelectField from '../../components/SelectField.jsx'
import DocumentNumberField from '../../components/DocumentNumberField.jsx'
import Label from '../../components/Label.jsx'
import FotoRapida from '../../components/FotoRapida.jsx'

const ACTIVITY_PHOTO_FILE_TYPE = 1

// instance (a PendingItem, from Reanudar) means this first contact already exists -- Guardar
// then PATCHes the client instead of POSTing a new instance, and re-attaches any newly staged
// photos one by one (there's no single creation call left to attach them all at once here).
// Both stay editable for as long as the backend's data_locked rule allows (a document exists or
// the process is completed), same as the rest of this process's data.
export default function PrimerContactoScreen({ processId, token, instance, onBack, onSaved }) {
  const [uploadIds, setUploadIds] = useState([])
  const [existingPhotos, setExistingPhotos] = useState([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!instance) return
    let cancelled = false
    apiFetch(`/process-instances/${instance.process_instance_id}/files?file_type_id=${ACTIVITY_PHOTO_FILE_TYPE}`, { token })
      .then(({ items }) => Promise.all(items.map((file) =>
        apiFetch(`/files/${file.file_id}/download-url`, { token }).then(({ url }) => ({ file_id: file.file_id, url })),
      )))
      .then((photos) => { if (!cancelled) setExistingPhotos(photos) })
      .catch(() => { if (!cancelled) setError('No se pudieron cargar las fotos guardadas.') })
    return () => { cancelled = true }
  }, [instance, token])

  const [clientName, setClientName] = useState(instance?.client.client_name ?? '')
  const [userDocumentType, setUserDocumentType] = useState(instance?.client.user_document_type ?? 1)
  const [documentNumber, setDocumentNumber] = useState(instance?.client.client_document_number ?? '')

  const docError = documentNumberError(userDocumentType, documentNumber)
  // The rest is recollected later on desktop -- one of name, document or a photo is enough to
  // save a visit, not all three.
  const hasPhoto = uploadIds.length > 0 || existingPhotos.length > 0
  const canSubmit = (clientName.trim() || documentNumber || hasPhoto) && !docError

  async function handleDeletePhoto(fileId) {
      if (!window.confirm('¿Eliminar esta foto? Esta acción no se puede deshacer.')) return
      try {
        await apiFetch(`/process-instances/${instance.process_instance_id}/files/${fileId}`, { method: 'DELETE', token })
        setExistingPhotos((current) => current.filter((photo) => photo.file_id !== fileId))
      } catch {
        setError('No se pudo eliminar la foto.')
      }
    }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setLoading(true)
    try {
      const client = {
        client_name: clientName.trim(),
        user_document_type: userDocumentType,
        client_document_number: documentNumber,
      }
      if (instance) {
        await apiFetch(`/process-instances/${instance.process_instance_id}/client`, { method: 'PATCH', token, body: client })
        for (const uploadId of uploadIds) {
          await apiFetch(`/process-instances/${instance.process_instance_id}/files`, {
            method: 'POST',
            token,
            body: { upload_id: uploadId, file_type_id: ACTIVITY_PHOTO_FILE_TYPE },
          })
        }
      } else {
        await apiFetch('/process-instances', {
          method: 'POST',
          token,
          body: { process_id: processId, client, upload_ids: uploadIds },
        })
      }
      onSaved()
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
      setLoading(false)
    }
  }

  return (
    <>
      <NavBar onBack={onBack} />
      <form onSubmit={handleSubmit} className="screen">
        <div className="screen-header">
          <i className="fi fi-rr-user-add" aria-hidden="true" />
          <h1 className="text-heading">Primer contacto</h1>
        </div>

        <TextField mandatory={false} label="Nombre" value={clientName} onChange={(event) => setClientName(event.target.value)} />
        <SelectField
          label="Tipo Documento"
          value={userDocumentType}
          onChange={(event) => setUserDocumentType(Number(event.target.value))}
          options={DOCUMENT_TYPES}
        />
        <DocumentNumberField
          mandatory={false}
          label="Número de identificación"
          documentType={userDocumentType}
          value={documentNumber}
          onChange={setDocumentNumber}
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

        {error && <p className="field-error">{error}</p>}

        <div className="action-zone">
          <button type="submit" className="btn-primary" disabled={!canSubmit || loading}>
            <i className="fi fi-rr-check" aria-hidden="true" />
            {loading ? 'Guardando…' : 'Guardar'}
          </button>
        </div>
      </form>
    </>
  )
}