import { useEffect, useRef, useState } from 'react'
import PINDigit from './PINDigit.jsx'

// A real text input, invisibly overlaid on the digit-box row, so the keyboard/paste/
// backspace all work normally -- the boxes are pure display driven by its value.
// `autoFocus` is a controlled effect (not the native attribute) so a screen with a second
// PINInput can focus it once the first one is filled, instead of both fighting for focus on mount.
// `keepFocus`: for a screen where this is the only thing to type (login, the Aprobar PIN modal)
// -- any click that isn't itself asking for focus (a button, a link, another field) hands focus
// straight back, so a click on the background, a label or a heading never silently loses it.
// Leave it off on a screen with more than one PINInput (two fields would fight over every click).
export default function PINInput({ value, onChange, length = 4, size = 'responsive', autoFocus = true, keepFocus = false }) {
  const inputRef = useRef(null)
  const [focused, setFocused] = useState(false)

  // Sets the focused state ourselves instead of relying only on the native onFocus event --
  // StrictMode double-invokes this effect in dev, which can otherwise leave the visual
  // "active" box out of sync with where focus actually ends up.
  function focusInput() {
    inputRef.current?.focus()
    setFocused(true)
  }

  useEffect(() => {
    if (!autoFocus) return
    focusInput()
    // The mount can happen while the window doesn't actually have OS-level focus -- the idle
    // timeout's own logout is the exact case: it fires while the user is away, so by the time
    // they come back, this ran on a backgrounded document and some browsers (Firefox in
    // particular) never gave it a real, visible focus. Reapplying focus the moment the window or
    // tab is actually looked at again fixes that regardless of why the first attempt didn't take.
    function onVisible() {
      if (document.visibilityState === 'visible') focusInput()
    }
    window.addEventListener('focus', focusInput)
    document.addEventListener('visibilitychange', onVisible)
    return () => {
      window.removeEventListener('focus', focusInput)
      document.removeEventListener('visibilitychange', onVisible)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoFocus])

  useEffect(() => {
    if (!keepFocus) return
    function onDocumentClick(event) {
      if (event.target.closest('button, a, input, textarea, select')) return
      focusInput()
    }
    document.addEventListener('click', onDocumentClick)
    return () => document.removeEventListener('click', onDocumentClick)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [keepFocus])

  return (
    <div className="pin-input" onClick={focusInput}>
      <input
        ref={inputRef}
        className="pin-input-hidden"
        type="password"
        inputMode="numeric"
        autoComplete="off"
        maxLength={length}
        value={value}
        onChange={(event) => onChange(event.target.value.replace(/\D/g, '').slice(0, length))}
        onBlur={() => setFocused(false)}
      />
      {Array.from({ length }).map((_, index) => (
        <PINDigit key={index} size={size} filled={index < value.length} active={focused && index === value.length} />
      ))}
    </div>
  )
}