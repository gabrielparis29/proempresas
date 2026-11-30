import { useEffect, useRef, useState } from 'react'
import { apiFetch } from '../api.js'

const ALLOWED_TYPES = ['image/jpeg', 'image/png']

// iPhones commonly capture/save photos as HEIC, which the backend's upload catalog has no slot
// for (uploads.py's ALLOWED_FORMATS_BY_TYPE only knows jpeg/png) -- converted to JPEG here
// instead of widening what the server accepts, so every stored photo stays viewable on any
// device later, not just Apple's. Works wherever the browser's own image decoder can read the
// source format (Safari decodes HEIC natively); anything neither accepted nor decodable here
// surfaces as a clear, readable error instead of a bare icon.
async function convertToJpeg(file) {
  const bitmap = await createImageBitmap(file)
  const canvas = document.createElement('canvas')
  canvas.width = bitmap.width
  canvas.height = bitmap.height
  canvas.getContext('2d').drawImage(bitmap, 0, 0)
  const blob = await new Promise((resolve, reject) =>
    canvas.toBlob((result) => (result ? resolve(result) : reject(new Error('toBlob failed'))), 'image/jpeg', 0.92),
  )
  return new File([blob], file.name.replace(/\.\w+$/, '.jpg'), { type: 'image/jpeg' })
}

// Fotos de la actividad, Primer Contacto's optional Foto rápida -- also reused for the Garantía
// sections' own image slots (fileTypeId 2/3/4), which accept the same JPG/PNG formats. Each
// photo stages and uploads itself the moment it's picked (POST /uploads, then PUT straight to
// storage) -- autosave just attaches whichever upload_ids finished staging by the time it fires.
// Entirely optional: onChange only ever reports photos that finished, so autosaving works the
// same with zero of them.
export default function FotoRapida({ token, onChange, fileTypeId = 1 }) {
  const [photos, setPhotos] = useState([])
  const inputRef = useRef(null)

  useEffect(() => {
    onChange(photos.filter((photo) => photo.status === 'uploaded').map((photo) => photo.uploadId))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [photos])

  function updatePhoto(localId, patch) {
    setPhotos((current) => current.map((photo) => (photo.localId === localId ? { ...photo, ...patch } : photo)))
  }

  async function stage(file) {
    const localId = `${Date.now()}-${Math.random()}`
    const previewUrl = URL.createObjectURL(file)
    setPhotos((current) => [...current, { localId, previewUrl, status: 'uploading', uploadId: null, reason: '' }])

    let uploadFile = file
    if (!ALLOWED_TYPES.includes(file.type)) {
      try {
        uploadFile = await convertToJpeg(file)
      } catch (error) {
        console.error('Foto rápida: formato no admitido ni convertible', file.type, error)
        updatePhoto(localId, { status: 'error', reason: `Formato no admitido (${file.type || 'desconocido'}). Usa JPG o PNG.` })
        return
      }
    }
    try {
      const staged = await apiFetch('/uploads', {
        method: 'POST',
        token,
        body: {
          file_type_id: fileTypeId,
          content_type: uploadFile.type,
          size_bytes: uploadFile.size,
          original_name: uploadFile.name,
        },
      })
      const putResponse = await fetch(staged.upload_url, { method: 'PUT', headers: staged.upload_headers, body: uploadFile })
      if (!putResponse.ok) throw new Error(`PUT ${putResponse.status}`)
      updatePhoto(localId, { status: 'uploaded', uploadId: staged.upload_id })
    } catch (error) {
      console.error('Foto rápida: no se pudo subir', error)
      updatePhoto(localId, { status: 'error', reason: 'No se pudo subir la foto. Revisa tu conexión e intenta de nuevo.' })
    }
  }

  function handleFiles(event) {
    Array.from(event.target.files).forEach(stage)
    event.target.value = ''
  }

  function remove(photo) {
    setPhotos((current) => current.filter((item) => item.localId !== photo.localId))
    URL.revokeObjectURL(photo.previewUrl)
    if (photo.uploadId) apiFetch(`/uploads/${photo.uploadId}`, { method: 'DELETE', token }).catch(() => {})
  }

  const firstError = photos.find((photo) => photo.status === 'error')

  return (
    <div>
      <div className="foto-rapida">
        {photos.map((photo) => (
          <div key={photo.localId} className="foto-rapida-item">
            <img src={photo.previewUrl} alt="" className="foto-rapida-thumb" />
            {photo.status === 'uploading' && <div className="foto-rapida-overlay">…</div>}
            {photo.status === 'error' && <div className="foto-rapida-overlay foto-rapida-overlay-error">!</div>}
            <button type="button" className="foto-rapida-remove" onClick={() => remove(photo)} aria-label="Quitar foto">
              <i className="fi fi-rr-cross-small" aria-hidden="true" />
            </button>
          </div>
        ))}
        <button type="button" className="foto-rapida-add" onClick={() => inputRef.current?.click()} aria-label="Agregar foto">
          <i className="fi fi-rr-camera" aria-hidden="true" />
        </button>
        {/* No `capture` attribute: that forces the OS straight into a one-shot camera, which is
            exactly the "take one, come back, take another" friction this is meant to avoid.
            Without it, the picker's own "Tomar foto o video" vs "Fototeca" choice still lets
            someone snap one with the phone's own camera UI, but it also means they can shoot
            several first in the phone's regular camera app, then come back here and multi-select
            all of them from the gallery in one go -- `multiple` already supports that today. */}
        <input
          ref={inputRef}
          type="file"
          accept="image/*"
          multiple
          className="foto-rapida-input"
          onChange={handleFiles}
        />
      </div>
      {firstError && <p className="field-error">{firstError.reason}</p>}
    </div>
  )
}