import Label from './Label.jsx'

// Groups a Colombian cellphone's 10 digits as "310 473 8570" while typing, the same live-masking
// approach DocumentNumberField uses for document numbers. The flag/+57 prefix is a display-only
// badge -- onChange always reports the plain 10-digit value, never the formatted one.
function formatPhone(digits) {
  return [digits.slice(0, 3), digits.slice(3, 6), digits.slice(6, 10)].filter(Boolean).join(' ')
}

// Where to put the cursor back in masked after formatting: right after the digitsBeforeCursor-th
// digit, so typing or deleting a digit never visually jumps past the one just touched.
function cursorPositionFor(masked, digitsBeforeCursor) {
  if (digitsBeforeCursor <= 0) return 0
  let seen = 0
  for (let i = 0; i < masked.length; i++) {
    if (/\d/.test(masked[i])) {
      seen++
      if (seen === digitsBeforeCursor) return i + 1
    }
  }
  return masked.length
}

export default function PhoneField({ label, mandatory = true, error, value, onChange, ...inputProps }) {
  function handleChange(event) {
    const digitsBeforeCursor = event.target.value.slice(0, event.target.selectionStart).replace(/\D/g, '').length
    const digits = event.target.value.replace(/\D/g, '').slice(0, 10)
    const masked = formatPhone(digits)
    const position = cursorPositionFor(masked, digitsBeforeCursor)

    event.target.value = masked
    event.target.setSelectionRange(position, position)
    onChange(digits)
  }

  return (
    <label className="field">
      <Label mandatory={mandatory}>{label}</Label>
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
          className={`field-input${error ? ' field-input-error' : ''}`}
          value={formatPhone(value ?? '')}
          onChange={handleChange}
          {...inputProps}
        />
      </span>
      {error && <span className="field-error">{error}</span>}
    </label>
  )
}
