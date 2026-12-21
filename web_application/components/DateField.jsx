import Label from './Label.jsx'
import { isFulfilled } from '../field_fulfillment.js'

// Years elapsed from an ISO "YYYY-MM-DD" to today, the plain calendar-age way (doesn't count this
// year until the month/day have actually come up) -- e.g. 1998-12-01 is 28 on 2026-12-02, but
// 1998-12-03 is still 27 that same day. Reads the birth date as plain numbers rather than through
// `new Date(isoDate)`, which parses as UTC midnight and can land on the wrong local day.
export function ageInYears(isoDate) {
  if (!isoDate) return null
  const [year, month, day] = isoDate.split('-').map(Number)
  if (!year || !month || !day) return null
  const today = new Date()
  const hadBirthdayThisYear = today.getMonth() + 1 > month || (today.getMonth() + 1 === month && today.getDate() >= day)
  return today.getFullYear() - year - (hadBirthdayThisYear ? 0 : 1)
}

// Matches Figma's DateField (calendar icon, DD/MM/AA) -- a native date input already shows its
// own calendar affordance and gives a real ISO date string for free, so it's used as-is here
// rather than reimplementing a picker. format="day" is Figma's other DateField variant (just
// "DD"), used for payday (a plain 1-31 day-of-month, not a full date) -- a native date input
// doesn't have a day-only mode, so that variant falls back to a plain number input.
//
// showAge adds a small reference-only years-elapsed figure to the left, the same way PhoneField
// shows its +57 prefix -- for Fecha de nacimiento/fundación, never for a date with no "age" to
// speak of (Fecha de Pago, a reference's own date). It's purely a display hint: the value itself
// is unaffected, and nothing here enforces any minimum/maximum age.
export default function DateField({ label, mandatory = true, error, fulfilled, format = 'full', showAge = false, value, ...inputProps }) {
  const age = showAge ? ageInYears(value) : null
  const applicable = mandatory && !inputProps.disabled
  const done = applicable && isFulfilled(value, fulfilled)
  const inputClassName = `field-input date-field${applicable && !done ? ' field-input-pending' : ''}${error ? ' field-input-error' : ''}`

  return (
    <label className="field">
      <Label mandatory={mandatory && !done}>{label}</Label>
      {format === 'day' ? (
        <input
          type="number"
          min={1}
          max={31}
          placeholder="DD"
          value={value}
          className={inputClassName}
          {...inputProps}
        />
      ) : showAge ? (
        <span className="date-field-wrap">
          {age !== null && (
            <span className="field-prefix date-field-age" aria-hidden="true">
              <span>{age}</span>
              <span className="date-field-age-divider" />
            </span>
          )}
          <input type="date" value={value} className={inputClassName} {...inputProps} />
        </span>
      ) : (
        <input type="date" value={value} className={inputClassName} {...inputProps} />
      )}
      {error && <span className="field-error">{error}</span>}
    </label>
  )
}
