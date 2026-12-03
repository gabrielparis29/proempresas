import Label from './Label.jsx'

// El número de matrícula inmobiliaria that Colombia's Oficinas de Registro de Instrumentos
// Públicos assign a property: 3 digits identifying the registry office, a hyphen, then up to 7
// digits for the property's own sequential number within it (e.g. "050-1234567") -- grouped live
// while typing the same way PhoneField masks a cellphone number. onChange always reports the
// plain digits, never the formatted value.
function formatMatricula(digits) {
  return [digits.slice(0, 3), digits.slice(3, 10)].filter(Boolean).join('-')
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

export default function MatriculaInmobiliariaField({ label, mandatory = true, error, value, onChange, ...inputProps }) {
  function handleChange(event) {
    const digitsBeforeCursor = event.target.value.slice(0, event.target.selectionStart).replace(/\D/g, '').length
    const digits = event.target.value.replace(/\D/g, '').slice(0, 10)
    const masked = formatMatricula(digits)
    const position = cursorPositionFor(masked, digitsBeforeCursor)

    event.target.value = masked
    event.target.setSelectionRange(position, position)
    onChange(digits)
  }

  return (
    <label className="field">
      <Label mandatory={mandatory}>{label}</Label>
      <input
        type="text"
        inputMode="numeric"
        className={`field-input${error ? ' field-input-error' : ''}`}
        value={formatMatricula(value ?? '')}
        onChange={handleChange}
        {...inputProps}
      />
      <span className="field-hint">Formato: 050-1234567</span>
      {error && <span className="field-error">{error}</span>}
    </label>
  )
}
