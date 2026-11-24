import Label from './Label.jsx'

// Matches Figma's DateField (calendar icon, DD/MM/AA) -- a native date input already shows its
// own calendar affordance and gives a real ISO date string for free, so it's used as-is here
// rather than reimplementing a picker. format="day" is Figma's other DateField variant (just
// "DD"), used for payday (a plain 1-31 day-of-month, not a full date) -- a native date input
// doesn't have a day-only mode, so that variant falls back to a plain number input.
export default function DateField({ label, mandatory = true, error, format = 'full', ...inputProps }) {
  return (
    <label className="field">
      <Label mandatory={mandatory}>{label}</Label>
      {format === 'day' ? (
        <input
          type="number"
          min={1}
          max={31}
          placeholder="DD"
          className={`field-input date-field${error ? ' field-input-error' : ''}`}
          {...inputProps}
        />
      ) : (
        <input type="date" className={`field-input date-field${error ? ' field-input-error' : ''}`} {...inputProps} />
      )}
      {error && <span className="field-error">{error}</span>}
    </label>
  )
}