import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react'
import { apiFetch } from '../api.js'
import Label from './Label.jsx'
import PdfThumbnail from './PdfThumbnail.jsx'

const PDF_CONTENT_TYPE = 'application/pdf'

function extensionLabel(contentType) {
  if (contentType === PDF_CONTENT_TYPE) return 'PDF'
  if (contentType.includes('spreadsheet')) return 'XLSX'
  return (contentType.split('/').pop() || '').toUpperCase()
}

function formatSize(bytes) {
  if (!bytes) return ''
  const mb = bytes / (1024 * 1024)
  return mb >= 1 ? `${mb.toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`
}

// A single-slot file upload (Certificado de Tradición y Libertad, Información Codeudores) --
// stages via POST /uploads + PUT like FotoRapida, but for one PDF/XLSX instead of many photos.
// Picking a new file doesn't need its own replace step: attach_file already deletes the previous
// file of a single-file type (uploads.py's SINGLE_FILE_TYPES) when a new one attaches. Removing
// one entirely (not replacing it) is the one thing that still needs its own button: a staged,
// not-yet-saved upload is just discarded locally (and its own staged row deleted); an already
// attached one is the parent's to delete, via onDelete, since that's the only side that knows the
// instance this field belongs to.
//
// Every file gets a local object URL the moment it's picked (no need to wait on the upload) so the
// eye button can open it right away; once a saved one comes back from the caller it's the
// presigned URL instead. PDFs additionally get a small first-page thumbnail (PdfThumbnail) --
// anything else (XLSX has no "first page" to show) falls back to a generic file icon.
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
    const previewUrl = URL.createObjectURL(file)
    previewUrlRef.current = previewUrl
    setStaged({ name: file.name, uploadId: null, status: 'uploading', reason: '', previewUrl, size: file.size })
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

  const current = staged
    ?? (existingFile ? { name: existingFile.original_name, status: 'existing', previewUrl: existingFile.url, size: existingFile.size_bytes } : null)
  const showThumbPreview = contentType === PDF_CONTENT_TYPE && Boolean(current?.previewUrl)
  const pending = mandatory && !current

  return (
    <div className="field">
      {label && <Label mandatory={pending}>{label}</Label>}
      {current ? (
        <div className="file-upload-field file-upload-field-filled">
          {showThumbPreview ? (
            <PdfThumbnail url={current.previewUrl} className="file-upload-thumb" />
          ) : (
            <span className="file-upload-thumb file-upload-thumb-generic">
              <i className={`fi fi-rr-file-${contentType === PDF_CONTENT_TYPE ? 'pdf' : 'spreadsheet'}`} aria-hidden="true" />
            </span>
          )}
          <div className="file-upload-info">
            <span className="file-upload-name">{current.name}{current.status === 'uploading' ? '…' : ''}</span>
            <span className="text-body-small text-muted">
              {extensionLabel(contentType)}{current.size ? ` · ${formatSize(current.size)}` : ''}
            </span>
          </div>
          {current.previewUrl && (
            <a className="file-upload-action" href={current.previewUrl} target="_blank" rel="noreferrer" aria-label="Ver archivo">
              <i className="fi fi-rr-eye" aria-hidden="true" />
            </a>
          )}
          {current.status !== 'uploading' && (
            <button type="button" className="file-upload-action file-upload-action-danger" onClick={handleRemove} aria-label="Quitar archivo">
              <i className="fi fi-rr-trash" aria-hidden="true" />
            </button>
          )}
        </div>
      ) : (
        <label className={`file-upload-field${pending ? ' file-upload-field-pending' : ''}`}>
          <i className="fi fi-rr-upload file-upload-icon" aria-hidden="true" />
          <span className="file-upload-placeholder">Seleccionar archivo</span>
          <span className="file-upload-badge">{extensionLabel(contentType)}</span>
          <input type="file" accept={accept} className="foto-rapida-input" onChange={handleFile} />
        </label>
      )}
      {staged?.status === 'error' && <p className="field-error">{staged.reason}</p>}
    </div>
  )
})

export default SingleFileField
