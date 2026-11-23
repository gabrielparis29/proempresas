import { useEffect, useRef, useState } from 'react'
import PINDigit from './PINDigit.jsx'

// A real text input, invisibly overlaid on the digit-box row, so the keyboard/paste/
// backspace all work normally -- the boxes are pure display driven by its value.
// `autoFocus` is a controlled effect (not the native attribute) so a screen with a second
// PINInput can focus it once the first one is filled, instead of both fighting for focus on mount.
export default function PINInput({ value, onChange, length = 4, size = 'responsive', autoFocus = true }) {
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
    if (autoFocus) focusInput()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoFocus])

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