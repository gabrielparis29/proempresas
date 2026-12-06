import { useEffect } from 'react'

const EDITABLE_TAGS = new Set(['INPUT', 'TEXTAREA', 'SELECT'])

function isEditingText(target) {
  return EDITABLE_TAGS.has(target.tagName) || target.isContentEditable
}

// Left/right arrow keys step through `keys` (in order, clamped at either end) -- a plain keyboard
// shortcut, no visual change. Skipped while focus is in a text field, <select> or other editable
// control, so normal cursor movement and native dropdown browsing keep working exactly as before.
export default function useArrowKeyTabs(keys, active, onChange) {
  useEffect(() => {
    function handleKeyDown(event) {
      if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return
      if (isEditingText(event.target)) return
      const index = keys.indexOf(active)
      if (index === -1) return
      const next = keys[index + (event.key === 'ArrowLeft' ? -1 : 1)]
      if (next !== undefined) onChange(next)
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [keys, active, onChange])
}
