import Label from './Label.jsx'

// Matches Figma's CurrencyField -- a plain numeric input with a fixed "COP" suffix badge.
export default function CurrencyField({ label, mandatory = true, error, ...inputProps }) {
  return (
    <label className="field">
      <Label mandatory={mandatory}>{label}</Label>
      <span className="field-suffix-wrap">
        <input type="number" className={`field-input${error ? ' field-input-error' : ''}`} {...inputProps} />
        <span className="field-suffix">COP</span>
      </span>
      {error && <span className="field-error">{error}</span>}
    </label>
  )
}