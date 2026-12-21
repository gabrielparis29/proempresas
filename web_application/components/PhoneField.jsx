import Label from './Label.jsx'
import { isFulfilled } from '../field_fulfillment.js'

// Groups a Colombian cellphone's 10 digits as "310 473 8570" while typing, the same live-masking
// approach DocumentNumberField uses for document numbers. The flag/+57 prefix is a display-only
// badge -- onChange always reports the plain 10-digit value, never the formatted one.
function formatPhone(digits) {
  return [digits.slice(0, 3), digits.slice(3, 6), digits.slice(6, 10)].filter(Boolean).join(' ')
}

// Where to put the cursor back in masked after formatting: right after the digitsBeforeCursor-th
// digit, so typing or deleting a digit never visually jumps past the one just touched -- unless
// skipSpace says the user just typed the space themselves (never on a deletion, which must land
// exactly here regardless, or a space could never be backspaced away), in which case it's
// pointless to leave the cursor sitting right in front of a space already there.
function cursorPositionFor(masked, digitsBeforeCursor, skipSpace) {
  if (digitsBeforeCursor <= 0) return 0
  let seen = 0
  for (let i = 0; i < masked.length; i++) {
    if (/\d/.test(masked[i])) {
      seen++
      if (seen === digitsBeforeCursor) {
        if (!skipSpace) return i + 1
        let position = i + 1
        while (position < masked.length && !/\d/.test(masked[position])) position++
        return position
      }
    }
  }
  return masked.length
}

export default function PhoneField({ label, mandatory = true, error, fulfilled, value, onChange, ...inputProps }) {
  const applicable = mandatory && !inputProps.disabled
  const done = applicable && isFulfilled(value, fulfilled)

  function handleChange(event) {
    const digitsBeforeCursor = event.target.value.slice(0, event.target.selectionStart).replace(/\D/g, '').length
    const digits = event.target.value.replace(/\D/g, '').slice(0, 10)
    const masked = formatPhone(digits)
    // event.nativeEvent.data is the character just typed, or null for a deletion/paste -- so this
    // is never true while backspacing.
    const position = cursorPositionFor(masked, digitsBeforeCursor, event.nativeEvent.data === ' ')

    event.target.value = masked
    event.target.setSelectionRange(position, position)
    onChange(digits)
  }

  return (
    <label className="field">
      <Label mandatory={mandatory && !done}>{label}</Label>
      <span className="field-prefix-wrap">
        <span className="field-prefix" aria-hidden="true">
          <svg className="field-prefix-flag" viewBox="0 0 3 2" preserveAspectRatio="xMidYMid slice">
            <rect width="3" height="1" fill="#FCD116" />
            <rect width="3" height="0.5" y="1" fill="#003893" />
            <rect width="3" height="0.5" y="1.5" fill="#CE1126" />
          </svg>
          <span>+57</span>
          <span className="field-prefix-divider" />
        </span>
        <input
          type="tel"
          inputMode="numeric"
          className={`field-input${applicable && !done ? ' field-input-pending' : ''}${error ? ' field-input-error' : ''}`}
          value={formatPhone(value ?? '')}
          onChange={handleChange}
          {...inputProps}
        />
      </span>
      {error && <span className="field-error">{error}</span>}
    </label>
  )
}
