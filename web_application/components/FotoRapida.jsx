import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { apiFetch } from '../api.js'
import PdfThumbnail from './PdfThumbnail.jsx'

const itemPop = {
  layout: true,
  initial: { opacity: 0, scale: 0.8 },
  animate: { opacity: 1, scale: 1 },
  exit: { opacity: 0, scale: 0.8, transition: { duration: 0.15 } },
  transition: { duration: 0.2 },
}

const ALLOWED_TYPES = ['image/jpeg', 'image/png']
const PDF_TYPE = 'application/pdf'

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
// sections' own image slots (fileTypeId 2/3/4, JPG/PNG only) and Información Financiera's optional
// photos (fileTypeId 9, acceptPdf): a PDF there is staged as-is, skipping convertToJpeg, and
// previewed with PdfThumbnail instead of a plain <img>. Each photo stages and uploads itself the
// moment it's picked (POST /uploads, then PUT straight to storage) -- autosave just attaches
// whichever upload_ids finished staging by the time it fires. Never blocks the save itself:
// onChange only ever reports photos that finished, so autosaving works the same with zero of them.
// mandatory is purely the same visual cue SingleFileField gives (a red "add" button once there's
// still no photo at all), for whichever caller currently needs at least one.
//
// existingPhotos (already attached, from an earlier save) render in this same row, right before
// the ones still staging, so the add button never gets pushed onto a line of its own the moment
// one photo exists -- it's one flex-wrap row of cards either way, not two stacked blocks. Removing
// an existing photo is the caller's call to confirm and carry out (onDeleteExisting), since only
// the caller knows which instance it's attached to and what completion it affects; a freshly
// staged, not-yet-attached one is just discarded locally with no confirmation, the same as always
// -- nothing has actually been saved yet for there to be anything to lose.
const FotoRapida = forwardRef(function FotoRapida(
  // fillHeight: Primer Contacto's own look -- the row fills whatever vertical space its
  // container gives it instead of a fixed row of 72px thumbnails, each photo scaling up as a
  // square to match, and the add button switching from a camera (nothing shot yet) to a plus
  // (there's already at least one) once there's something to add *to*. Every other caller
  // (Garantía, Información Financiera) leaves this off and keeps today's fixed-size grid.
  { token, onChange, fileTypeId = 1, acceptPdf = false, existingPhotos = [], onDeleteExisting, fillHeight = false, mandatory = false },
  ref,
) {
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
    const isPdfFile = acceptPdf && file.type === PDF_TYPE
    const previewUrl = URL.createObjectURL(file)
    setPhotos((current) => [...current, { localId, previewUrl, status: 'uploading', uploadId: null, reason: '', isPdf: isPdfFile }])

    let uploadFile = file
    if (!isPdfFile && !ALLOWED_TYPES.includes(file.type)) {
      try {
        uploadFile = await convertToJpeg(file)
      } catch (error) {
        console.error('Foto rápida: formato no admitido ni convertible', file.type, error)
        const allowedHint = acceptPdf ? 'JPG, PNG o PDF' : 'JPG o PNG'
        updatePhoto(localId, { status: 'error', reason: `Formato no admitido (${file.type || 'desconocido'}). Usa ${allowedHint}.` })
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

  // Lets the screen itself feed in files dropped anywhere on the page (DropOverlay), exactly as
  // if they'd been picked with "Agregar foto".
  useImperativeHandle(ref, () => ({ acceptFiles: (files) => Array.from(files).forEach(stage) }))

  function remove(photo) {
    setPhotos((current) => current.filter((item) => item.localId !== photo.localId))
    URL.revokeObjectURL(photo.previewUrl)
    if (photo.uploadId) apiFetch(`/uploads/${photo.uploadId}`, { method: 'DELETE', token }).catch(() => {})
  }

  const firstError = photos.find((photo) => photo.status === 'error')
  const hasAnyPhoto = existingPhotos.length > 0 || photos.length > 0
  const itemClassName = `foto-rapida-item${fillHeight ? ' foto-rapida-item-fill' : ''}`

  return (
    <div className={fillHeight ? 'foto-rapida-wrap-fill' : undefined}>
      <div className={`foto-rapida${fillHeight ? ' foto-rapida-fill' : ''}`}>
        <AnimatePresence>
          {existingPhotos.map((photo) => (
            <motion.div key={photo.file_id} className={itemClassName} {...itemPop}>
              {photo.isPdf ? (
                <PdfThumbnail url={photo.url} className="foto-rapida-thumb" />
              ) : (
                <img src={photo.url} alt="" className="foto-rapida-thumb" />
              )}
              <button
                type="button"
                className="foto-rapida-remove"
                onClick={() => onDeleteExisting(photo.file_id)}
                aria-label="Quitar foto"
              >
                <i className="fi fi-rr-cross-small" aria-hidden="true" />
              </button>
            </motion.div>
          ))}
          {photos.map((photo) => (
            <motion.div key={photo.localId} className={itemClassName} {...itemPop}>
              {photo.isPdf ? (
                <PdfThumbnail url={photo.previewUrl} className="foto-rapida-thumb" />
              ) : (
                <img src={photo.previewUrl} alt="" className="foto-rapida-thumb" />
              )}
              {photo.status === 'uploading' && <div className="foto-rapida-overlay">…</div>}
              {photo.status === 'error' && <div className="foto-rapida-overlay foto-rapida-overlay-error">!</div>}
              <button type="button" className="foto-rapida-remove" onClick={() => remove(photo)} aria-label="Quitar foto">
                <i className="fi fi-rr-cross-small" aria-hidden="true" />
              </button>
            </motion.div>
          ))}
        </AnimatePresence>
        <button
          type="button"
          className={`foto-rapida-add${mandatory && !hasAnyPhoto ? ' foto-rapida-add-pending' : ''}`}
          onClick={() => inputRef.current?.click()}
          aria-label="Agregar foto"
        >
          <i className={`fi ${fillHeight && hasAnyPhoto ? 'fi-rr-plus-small' : 'fi-rr-camera'}`} aria-hidden="true" />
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
          accept={acceptPdf ? 'image/*,application/pdf' : 'image/*'}
          multiple
          className="foto-rapida-input"
          onChange={handleFiles}
        />
      </div>
      {firstError && <p className="field-error">{firstError.reason}</p>}
    </div>
  )
})

export default FotoRapida