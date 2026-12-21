import Label from './Label.jsx'
import { isFulfilled } from '../field_fulfillment.js'

// Pesos are whole numbers in everyday Colombian use -- the field only ever shows and accepts an
// integer, grouped with dots every 3 digits ("100.000") the same live-masking way a document
// number formats itself while typing. onChange reports a plain number, or null when cleared --
// never 0, which the backend's own `float | None` fields (gt=0) would reject outright.
function formatAmount(digits) {
  return digits.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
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

export default function CurrencyField({ label, mandatory = true, error, fulfilled, value, onChange, ...inputProps }) {
  const digits = value === '' || value == null ? '' : String(Math.round(Number(value)))
  const applicable = mandatory && !inputProps.disabled
  const done = applicable && isFulfilled(value, fulfilled)

  function handleChange(event) {
    const digitsBeforeCursor = event.target.value.slice(0, event.target.selectionStart).replace(/\D/g, '').length
    const nextDigits = event.target.value.replace(/\D/g, '')
    const masked = formatAmount(nextDigits)
    const position = cursorPositionFor(masked, digitsBeforeCursor)

    event.target.value = masked
    event.target.setSelectionRange(position, position)
    onChange(nextDigits === '' ? null : Number(nextDigits))
  }

  return (
    <label className="field">
      <Label mandatory={mandatory && !done}>{label}</Label>
      <span className="field-prefix-suffix-wrap">
        <span className="field-prefix" aria-hidden="true">$</span>
        <input
          type="text"
          inputMode="numeric"
          className={`field-input${applicable && !done ? ' field-input-pending' : ''}${error ? ' field-input-error' : ''}`}
          value={formatAmount(digits)}
          onChange={handleChange}
          {...inputProps}
        />
        <span className="field-suffix">COP</span>
      </span>
      {error && <span className="field-error">{error}</span>}
    </label>
  )
}
