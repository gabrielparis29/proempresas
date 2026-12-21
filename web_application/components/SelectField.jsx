import Label from './Label.jsx'
import { isFulfilled } from '../field_fulfillment.js'

// Matches Figma's FormField component (Usage=Select, Mandatory=True/False) --
// the closed state shows a solid right-pointing caret, not a native dropdown arrow.
// locked is a small left-side lock icon for a select that's disabled because its value is fixed
// by another field on the same card (Tipo de codeudor once Vínculo is Firma personal), not just
// disabled in general -- the same way PhoneField's own flag badge sits to the left of its input.
export default function SelectField({ label, mandatory = true, options, error, locked = false, placeholder = 'Selecciona…', fulfilled, value, ...selectProps }) {
  const applicable = mandatory && !selectProps.disabled
  const done = applicable && isFulfilled(value, fulfilled)
  return (
    <label className="field">
      <Label mandatory={mandatory && !done}>{label}</Label>
      <span className="field-select-wrap">
        {locked && <i className="fi fi-rr-lock field-select-lock" aria-hidden="true" />}
        <select
          className={`field-input field-select${applicable && !done ? ' field-input-pending' : ''}${error ? ' field-input-error' : ''}${locked ? ' field-select-locked' : ''}`}
          value={value}
          {...selectProps}
        >
          <option value="" disabled hidden>{placeholder}</option>
          {options.map((option) => (
            <option key={option.value} value={option.value}>{option.label}</option>
          ))}
        </select>
        <i className="fi fi-rr-caret-right field-select-caret" aria-hidden="true" />
      </span>
      {error && <span className="field-error">{error}</span>}
    </label>
  )
}