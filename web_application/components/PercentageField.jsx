import Label from './Label.jsx'
import { isFulfilled } from '../field_fulfillment.js'

// Matches Figma's PercentageField -- Tasa's own rate, which in practice is always a single digit
// point something (2.8, 3.45...), so plain digits typed with no decimal point of their own are
// read as that shape directly: "28" becomes 2.8, "345" becomes 3.45. Typing the point yourself,
// or editing a value that already has one, is left alone like any ordinary number field -- once a
// point exists (typed or just inserted), nothing here reformats it again. The native step arrows
// move by a tenth, not a whole point, matching how fine these rates actually are.
export default function PercentageField({ label, mandatory = true, error, fulfilled, value, onChange, ...inputProps }) {
  const applicable = mandatory && !inputProps.disabled
  const done = applicable && isFulfilled(value, fulfilled)

  function handleChange(event) {
    const raw = event.target.value
    const digits = raw.replace(/\D/g, '')
    const formatted = !raw.includes('.') && digits.length >= 2 ? `${digits[0]}.${digits.slice(1)}` : raw
    if (formatted !== raw) event.target.value = formatted
    onChange(formatted === '' ? null : Number(formatted))
  }

  return (
    <label className="field">
      <Label mandatory={mandatory && !done}>{label}</Label>
      <span className="field-suffix-wrap">
        <input
          type="number"
          min={0}
          max={100}
          step={0.1}
          className={`field-input${applicable && !done ? ' field-input-pending' : ''}${error ? ' field-input-error' : ''}`}
          value={value}
          onChange={handleChange}
          {...inputProps}
        />
        <span className="field-suffix">%</span>
      </span>
      {error && <span className="field-error">{error}</span>}
    </label>
  )
}
