import Label from './Label.jsx'
import { isFulfilled } from '../field_fulfillment.js'

// Matches Figma's FormField component (Usage=Text, Mandatory=True/False).
export default function TextField({ label, mandatory = true, error, fulfilled, value, ...inputProps }) {
  const applicable = mandatory && !inputProps.disabled
  const done = applicable && isFulfilled(value, fulfilled)
  return (
    <label className="field">
      <Label mandatory={mandatory && !done}>{label}</Label>
      <input
        className={`field-input${applicable && !done ? ' field-input-pending' : ''}${error ? ' field-input-error' : ''}`}
        value={value}
        {...inputProps}
      />
      {error && <span className="field-error">{error}</span>}
    </label>
  )
}