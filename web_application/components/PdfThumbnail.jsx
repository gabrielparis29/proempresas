import { useEffect, useRef, useState } from 'react'
import pdfWorkerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url'

const PREVIEW_WIDTH = 120

// A small first-page preview for an uploaded PDF, rendered client-side with pdf.js so it looks
// the same on every device -- native <embed>/<iframe> PDF viewers don't render inline on most
// mobile browsers, and these forms get filled out from a phone as often as a desktop. pdfjs-dist
// is only pulled in (dynamic import) when a PDF actually needs previewing, not on every page load.
export default function PdfThumbnail({ url, className = 'pdf-thumbnail' }) {
  const canvasRef = useRef(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    if (!url) return undefined
    let cancelled = false
    let renderTask = null
    setFailed(false)
    import('pdfjs-dist')
      .then(({ getDocument, GlobalWorkerOptions }) => {
        GlobalWorkerOptions.workerSrc = pdfWorkerUrl
        return getDocument({ url }).promise
      })
      .then((pdf) => pdf.getPage(1))
      .then((page) => {
        if (cancelled) return undefined
        const scale = PREVIEW_WIDTH / page.getViewport({ scale: 1 }).width
        const viewport = page.getViewport({ scale })
        const canvas = canvasRef.current
        if (!canvas) return undefined
        canvas.width = Math.ceil(viewport.width)
        canvas.height = Math.ceil(viewport.height)
        renderTask = page.render({ canvasContext: canvas.getContext('2d'), viewport })
        return renderTask.promise
      })
      .catch(() => { if (!cancelled) setFailed(true) })
    return () => {
      cancelled = true
      renderTask?.cancel()
    }
  }, [url])

  if (!url || failed) return null
  return <canvas ref={canvasRef} className={className} aria-label="Vista previa de la primera página del PDF" />
}
