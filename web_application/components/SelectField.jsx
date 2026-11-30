import Label from './Label.jsx'

// Matches Figma's FormField component (Usage=Select, Mandatory=True/False) --
// the closed state shows a solid right-pointing caret, not a native dropdown arrow.
export default function SelectField({ label, mandatory = true, options, error, ...selectProps }) {
  return (
    <label className="field">
      <Label mandatory={mandatory}>{label}</Label>
      <span className="field-select-wrap">
        <select className={`field-input field-select${error ? ' field-input-error' : ''}`} {...selectProps}>
          <option value="" disabled hidden>Selecciona…</option>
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