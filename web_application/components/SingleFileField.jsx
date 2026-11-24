import { useState } from 'react'
import { apiFetch } from '../api.js'
import Label from './Label.jsx'

// A single-slot file upload (Certificado de Tradición y Libertad, Información Codeudores) --
// stages via POST /uploads + PUT like FotoRapida, but for one PDF/XLSX instead of many photos.
// Picking a new file doesn't need its own replace/remove step: attach_file already deletes the
// previous file of a single-file type (uploads.py's SINGLE_FILE_TYPES) when a new one attaches.
export default function SingleFileField({ label, mandatory = false, token, fileTypeId, accept, contentType, existingFile, onChange }) {
  const [staged, setStaged] = useState(null)

  async function handleFile(event) {
    const file = event.target.files[0]
    event.target.value = ''
    if (!file) return
    setStaged({ name: file.name, status: 'uploading', reason: '' })
    try {
      const upload = await apiFetch('/uploads', {
        method: 'POST',
        token,
        body: { file_type_id: fileTypeId, content_type: contentType, size_bytes: file.size, original_name: file.name },
      })
      const response = await fetch(upload.upload_url, { method: 'PUT', headers: upload.upload_headers, body: file })
      if (!response.ok) throw new Error(`PUT ${response.status}`)
      setStaged({ name: file.name, status: 'uploaded', reason: '' })
      onChange(upload.upload_id)
    } catch {
      setStaged({ name: file.name, status: 'error', reason: 'No se pudo subir el archivo.' })
      onChange(null)
    }
  }

  const current = staged ?? (existingFile ? { name: existingFile.original_name, status: 'existing' } : null)

  return (
    <div className="field">
      <Label mandatory={mandatory}>{label}</Label>
      <div className="single-file-field">
        <span className="text-body-small text-muted">
          {current ? `${current.name}${current.status === 'uploading' ? '…' : ''}` : 'Sin archivo.'}
        </span>
        <label className="single-file-button">
          Seleccionar archivo
          <input type="file" accept={accept} className="foto-rapida-input" onChange={handleFile} />
        </label>
      </div>
      {staged?.status === 'error' && <p className="field-error">{staged.reason}</p>}
    </div>
  )
}