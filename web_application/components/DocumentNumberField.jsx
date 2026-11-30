import TextField from './TextField.jsx'
import { canonicalDocumentNumber, maskDocumentNumber } from '../document_number.js'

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

// A document number formats itself while typing, the way a card number field does -- NIT gets
// its closing -digit placed automatically, CC/CE get thousands dots. onChange always reports the
// canonical, unmasked value (what documentNumberError/document_number_is_valid expect); the dots
// (or dash) are display-only, never part of the value a screen stores.
export default function DocumentNumberField({ documentType, value, onChange, ...fieldProps }) {
  function handleChange(event) {
    const digitsBeforeCursor = event.target.value.slice(0, event.target.selectionStart).replace(/\D/g, '').length
    const canonical = canonicalDocumentNumber(documentType, event.target.value)
    const masked = maskDocumentNumber(documentType, canonical)
    const position = cursorPositionFor(masked, digitsBeforeCursor)

    event.target.value = masked
    event.target.setSelectionRange(position, position)
    onChange(canonical)
  }

  return <TextField inputMode="numeric" {...fieldProps} value={maskDocumentNumber(documentType, value)} onChange={handleChange} />
}
