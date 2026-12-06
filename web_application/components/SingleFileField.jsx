import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react'
import { apiFetch } from '../api.js'
import Label from './Label.jsx'
import PdfThumbnail from './PdfThumbnail.jsx'

const PDF_CONTENT_TYPE = 'application/pdf'

// A single-slot file upload (Certificado de Tradición y Libertad, Información Codeudores) --
// stages via POST /uploads + PUT like FotoRapida, but for one PDF/XLSX instead of many photos.
// Picking a new file doesn't need its own replace step: attach_file already deletes the previous
// file of a single-file type (uploads.py's SINGLE_FILE_TYPES) when a new one attaches. Removing
// one entirely (not replacing it) is the one thing that still needs its own button: a staged,
// not-yet-saved upload is just discarded locally (and its own staged row deleted); an already
// attached one is the parent's to delete, via onDelete, since that's the only side that knows the
// instance this field belongs to.
//
// PDFs (not XLSX -- a spreadsheet has no "first page" to show) get a small preview underneath:
// a local object URL for a just-picked file (instant, no need to wait on the upload), or the
// existing file's presigned URL once a saved one comes back from the caller.
const SingleFileField = forwardRef(function SingleFileField(
  { label, mandatory = false, token, fileTypeId, accept, contentType, existingFile, onChange, onDelete },
  ref,
) {
  const [staged, setStaged] = useState(null)
  const previewUrlRef = useRef(null)

  function revokeStagedPreview() {
    if (previewUrlRef.current) {
      URL.revokeObjectURL(previewUrlRef.current)
      previewUrlRef.current = null
    }
  }

  function handleFile(event) {
    const file = event.target.files[0]
    event.target.value = ''

    processFile(file)
  }

  useEffect(() => revokeStagedPreview, [])

  async function processFile(file) {
    if (!file) return
    if (staged?.status === 'uploading') return
    revokeStagedPreview()
    const previewUrl = contentType === PDF_CONTENT_TYPE ? URL.createObjectURL(file) : null
    previewUrlRef.current = previewUrl
    setStaged({ name: file.name, uploadId: null, status: 'uploading', reason: '', previewUrl })
    try {
      const upload = await apiFetch('/uploads', {
        method: 'POST',
        token,
        body: { file_type_id: fileTypeId, content_type: contentType, size_bytes: file.size, original_name: file.name },
      })
      const response = await fetch(upload.upload_url, { method: 'PUT', headers: upload.upload_headers, body: file })
      if (!response.ok) throw new Error(`PUT ${response.status}`)
      setStaged((current) => ({ ...current, uploadId: upload.upload_id, status: 'uploaded' }))
      onChange(upload.upload_id)
    } catch {
      setStaged((current) => ({ ...current, uploadId: null, status: 'error', reason: 'No se pudo subir el archivo.' }))
      onChange(null)
    }
  }

  async function handleRemove() {
    if (staged) {
      if (staged.uploadId) apiFetch(`/uploads/${staged.uploadId}`, { method: 'DELETE', token }).catch(() => { })
      revokeStagedPreview()
      setStaged(null)
      onChange(null)
      return
    }
    if (!window.confirm('¿Eliminar este archivo? Esta acción no se puede deshacer.')) return
    await onDelete()
  }

  // Lets the screen itself feed in a file dropped anywhere on the page (DropOverlay) exactly as
  // if it had been picked with "Seleccionar archivo" -- the field doesn't need its own drop zone.
  useImperativeHandle(ref, () => ({ acceptFile: processFile }))

  const current = staged ?? (existingFile ? { name: existingFile.original_name, status: 'existing', previewUrl: existingFile.url } : null)
  const showPreview = contentType === PDF_CONTENT_TYPE && Boolean(current?.previewUrl)

  return (
    <div className="field">
      {label && <Label mandatory={mandatory}>{label}</Label>}
      <div className="single-file-field">
        <span className="text-body-small text-muted">
          {current ? `${current.name}${current.status === 'uploading' ? '…' : ''}` : 'Sin archivo.'}
        </span>
        <label className="single-file-button">
          Seleccionar archivo
          <input type="file" accept={accept} className="foto-rapida-input" onChange={handleFile} />
        </label>
        {current && current.status !== 'uploading' && (
          <button type="button" className="single-file-remove" onClick={handleRemove} aria-label="Quitar archivo">
            <i className="fi fi-rr-trash" aria-hidden="true" />
          </button>
        )}
      </div>
      {showPreview && <PdfThumbnail url={current.previewUrl} />}
      {staged?.status === 'error' && <p className="field-error">{staged.reason}</p>}
    </div>
  )
})

export default SingleFileField