import Label from './Label.jsx'
import { isFulfilled } from '../field_fulfillment.js'

// Colombia's RUNT plate shape per vehicle category -- Y is a letter slot, X is a digit slot, any
// other character (the space) is a literal separator inserted automatically while typing, the
// same live-masking approach every other formatted field in this app uses. Sourced from
// placaycedula.com.co and Grokipedia's "Vehicle registration plates of Colombia":
// - Car-family and public-service (particular, SUV, pickup, furgón/van, taxi, bus, microbús,
//   camión): "AAA123".
// - Motocicleta: "AAA12B" -- the current RUNT format (3 letters, 2 digits, 1 letter). Bikes
//   registered before ~2013 may only carry 5 characters ("AAA12"); revisit if that turns out to
//   matter here.
// - Remolque/Semirremolque: "R12345" or "S12345" -- one letter, five digits.
// Motocarro, Tractocamión, Maquinaria amarilla and Tractor agrícola have no single confirmed RUNT
// format across sources (or no standard plate at all), so they're left as free text; so is "Otro".
const PLATE_PATTERNS = {
  1: 'YYY XXX', // Automóvil particular
  2: 'YYY XXX', // Camioneta SUV
  3: 'YYY XXX', // Camioneta Pickup
  4: 'YYY XXX', // Furgón / Van
  5: 'YYY XXX', // Taxi
  6: 'YYY XXY', // Motocicleta
  8: 'YYY XXX', // Camión ligero
  9: 'YYY XXX', // Camión pesado
  11: 'YYY XXX', // Bus
  12: 'YYY XXX', // Microbús / Buseta
  15: 'Y XXXXX', // Remolque / Semirremolque
}

const HINTS = {
  0: 'Sin formato estándar definido',
  1: 'Formato: AAA123', 2: 'Formato: AAA123', 3: 'Formato: AAA123', 4: 'Formato: AAA123',
  5: 'Formato: AAA123', 6: 'Formato: AAA12B', 7: 'Sin formato estándar definido',
  8: 'Formato: AAA123', 9: 'Formato: AAA123', 10: 'Sin formato estándar definido',
  11: 'Formato: AAA123', 12: 'Formato: AAA123', 13: 'Sin formato estándar definido',
  14: 'Sin formato estándar definido', 15: 'Formato: R12345 o S12345',
}

// Builds the masked display value one mask token at a time: a letter/digit slot consumes the next
// matching character from the cleaned input (skipping any of the wrong kind along the way, so a
// stray digit typed into a letter slot is simply dropped, never misplaced); any other mask
// character is a literal, inserted once typing has reached that point.
function formatPlate(value, mask) {
  const clean = value.toUpperCase().replace(/[^A-Z0-9]/g, '')
  if (!mask) return clean.slice(0, 10)
  let result = ''
  let i = 0
  for (const token of mask) {
    if (token !== 'Y' && token !== 'X') {
      if (i >= clean.length) break
      result += token
      continue
    }
    let matched = false
    while (i < clean.length) {
      const char = clean[i]
      i++
      if (/[A-Z]/.test(char) === (token === 'Y')) {
        result += char
        matched = true
        break
      }
    }
    if (!matched) break
  }
  return result
}

function alnumBeforeCursor(value, cursorIndex) {
  return value.slice(0, cursorIndex).replace(/[^A-Za-z0-9]/g, '').length
}

// Where to put the cursor back in masked after formatting: right after the alnumCount-th
// letter/digit, so typing or deleting a character never visually jumps past the one just touched.
function cursorPositionFor(masked, alnumCount) {
  if (alnumCount <= 0) return 0
  let seen = 0
  for (let i = 0; i < masked.length; i++) {
    if (/[A-Z0-9]/.test(masked[i])) {
      seen++
      if (seen === alnumCount) return i + 1
    }
  }
  return masked.length
}

export default function LicensePlateField({ label, mandatory = true, error, fulfilled, value, vehicleTypeId, onChange, ...inputProps }) {
  const mask = PLATE_PATTERNS[vehicleTypeId]
  const hint = HINTS[vehicleTypeId]
  const applicable = mandatory && !inputProps.disabled
  const done = applicable && isFulfilled(value, fulfilled)

  function handleChange(event) {
    const alnumCount = alnumBeforeCursor(event.target.value, event.target.selectionStart)
    const masked = formatPlate(event.target.value, mask)
    const position = cursorPositionFor(masked, alnumCount)

    event.target.value = masked
    event.target.setSelectionRange(position, position)
    onChange(masked.replace(/[^A-Z0-9]/g, ''))
  }

  return (
    <label className="field">
      <Label mandatory={mandatory && !done}>{label}</Label>
      <input
        type="text"
        className={`field-input${applicable && !done ? ' field-input-pending' : ''}${error ? ' field-input-error' : ''}`}
        value={formatPlate(value ?? '', mask)}
        onChange={handleChange}
        {...inputProps}
      />
      {hint && <span className="field-hint">{hint}</span>}
      {error && <span className="field-error">{error}</span>}
    </label>
  )
}
