import Label from './Label.jsx'

// Matches Figma's FormField component (Usage=Text, Mandatory=True/False).
export default function TextField({ label, mandatory = true, error, ...inputProps }) {
  return (
    <label className="field">
      <Label mandatory={mandatory}>{label}</Label>
      <input className={`field-input${error ? ' field-input-error' : ''}`} {...inputProps} />
      {error && <span className="field-error">{error}</span>}
    </label>
  )
}