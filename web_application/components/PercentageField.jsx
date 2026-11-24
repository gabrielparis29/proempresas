import Label from './Label.jsx'

// Matches Figma's PercentageField -- a plain numeric input with a fixed "%" suffix badge.
export default function PercentageField({ label, mandatory = true, error, ...inputProps }) {
  return (
    <label className="field">
      <Label mandatory={mandatory}>{label}</Label>
      <span className="field-suffix-wrap">
        <input type="number" min={0} max={100} className={`field-input${error ? ' field-input-error' : ''}`} {...inputProps} />
        <span className="field-suffix">%</span>
      </span>
      {error && <span className="field-error">{error}</span>}
    </label>
  )
}