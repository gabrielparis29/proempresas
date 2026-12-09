import { useEffect, useState } from 'react'
import { motion } from 'motion/react'

// Shared `accept` predicates for telling apart a PDF/XLSX field from a photo gallery sharing the
// same accordion, by the dragged file's own type.
export const isPdf = (type) => type === 'application/pdf'
export const isXlsx = (type) => type === 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
export const isImage = (type) => type.startsWith('image/')

// Lets a file (or, for a photo gallery, several) dropped anywhere on the screen land on whichever
// field is relevant right now, instead of having to hit that field's own small box -- targets is
// computed by the screen itself from which accordion (and, for Codeudores, which sub-tab) is
// currently open, so it's never ambiguous: empty while nothing open can take a drop. Most
// accordions have just one target; Garantía - Bien Inmueble and Información Financiera each pair
// a PDF/XLSX field with a photo gallery, told apart by the dragged file's own type (an `accept`
// predicate per target) rather than making the person choose, since a photo is never mistaken for
// a PDF. Consulta Centrales De Riesgo's own Cédula + Autorización and Consulta genuinely both
// want a PDF, so there `accept` can't tell them apart -- the screen splits left and right instead.
// The window-level listener stays registered (and keeps the browser from navigating away to show
// the raw file) even with no target, since a stray drag can land anywhere on the page.
export default function DropOverlay({ targets }) {
  const [isDragging, setIsDragging] = useState(false)
  const [draggedType, setDraggedType] = useState('')
  const active = targets.length > 0

  useEffect(() => {
    function onDragOver(event) {
      event.preventDefault()
    }
    function onWindowDrop(event) {
      event.preventDefault()
    }
    window.addEventListener('dragover', onDragOver)
    window.addEventListener('drop', onWindowDrop)
    return () => {
      window.removeEventListener('dragover', onDragOver)
      window.removeEventListener('drop', onWindowDrop)
    }
  }, [])

  useEffect(() => {
    if (!active) {
      setIsDragging(false)
      return
    }

    let depth = 0
    function onDragEnter(event) {
      event.preventDefault()
      depth += 1
      setDraggedType(event.dataTransfer.items?.[0]?.type ?? '')
      setIsDragging(true)
    }
    function onDragLeave(event) {
      event.preventDefault()
      depth = Math.max(0, depth - 1)
      if (depth === 0) setIsDragging(false)
    }
    function onWindowDrop() {
      depth = 0
      setIsDragging(false)
    }
    window.addEventListener('dragenter', onDragEnter)
    window.addEventListener('dragleave', onDragLeave)
    window.addEventListener('drop', onWindowDrop)
    return () => {
      window.removeEventListener('dragenter', onDragEnter)
      window.removeEventListener('dragleave', onDragLeave)
      window.removeEventListener('drop', onWindowDrop)
      setIsDragging(false)
    }
  }, [active])

  // Falls back to every target when the dragged type matches none (an unknown/blank type, or a
  // format nothing here declared) -- better to let the person pick than to show nothing at all.
  const matching = targets.filter((target) => !target.accept || target.accept(draggedType))
  const visibleTargets = matching.length > 0 ? matching : targets

  function handleDrop(target, event) {
    event.preventDefault()
    event.stopPropagation()
    setIsDragging(false)
    if (event.dataTransfer.files.length > 0) target.onDrop(event.dataTransfer.files)
  }

  const visible = isDragging && active

  // Kept mounted (just opacity 0 and non-interactive) instead of added/removed via AnimatePresence
  // -- backdrop-filter on a freshly-mounted element doesn't composite instantly, so appearing from
  // nothing made the blur visibly ramp up after the fade-in. Staying mounted keeps that layer
  // already warmed up, so the blur is already there the moment it fades in.
  return (
    <motion.div
      className="drop-overlay"
      initial={false}
      animate={{ opacity: visible ? 1 : 0 }}
      transition={{ duration: 0.15 }}
      style={{ pointerEvents: visible ? 'auto' : 'none' }}
    >
      {visibleTargets.map((target) => (
        <div
          key={target.key}
          className="drop-overlay-zone"
          onDragOver={(event) => event.preventDefault()}
          onDrop={(event) => handleDrop(target, event)}
        >
          <span className="text-body-small">{target.label}</span>
        </div>
      ))}
    </motion.div>
  )
}
