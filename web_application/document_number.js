// Mirrors application_backend/document_numbers.py: NIT (0) is 9 digits, a hyphen and one
// check digit; CC and CE (1, 2) are 1 to 10 digits. Shared by any screen that collects a
// document number -- CreateUserScreen (a new Ejecutivo) and PrimerContactoScreen (a client).
export const DOCUMENT_TYPES = [
  { value: 0, label: 'NIT' },
  { value: 1, label: 'C.C' },
  { value: 2, label: 'C.E' },
]

// NIT identifies a company, never a person -- for a natural-person document (a client who's
// Natural, or a codeudor, who's always a person and never a company) it's never a valid choice.
export const NATURAL_DOCUMENT_TYPES = DOCUMENT_TYPES.filter((type) => type.value !== 0)

const NIT_PATTERN = /^\d{9}-\d$/
const PERSON_PATTERN = /^\d{1,10}$/

export function documentNumberError(documentType, documentNumber) {
  if (!documentNumber) return null
  const valid = (documentType === 0 ? NIT_PATTERN : PERSON_PATTERN).test(documentNumber)
  if (valid) return null
  return documentType === 0 ? 'Formato esperado: 123456789-0' : 'Solo dígitos, máximo 10.'
}

// Primer contacto can be saved without a document number -- Pendientes shows this instead, so
// it's still clear which type was picked even with nothing typed in yet.
export function unknownDocumentLabel(documentType) {
  const label = DOCUMENT_TYPES.find((type) => type.value === documentType)?.label ?? ''
  return `${label} Desconocido`.trim()
}

const DOCUMENT_TYPE_PREFIX = { 0: 'NIT', 1: 'CC', 2: 'CE' }

// "CC: 1.007.401.573" -- thousands dots on the plain CC/CE digit count. Not applied to NIT,
// which already has its own fixed 123456789-0 shape.
export function formatDocumentNumber(documentType, documentNumber) {
  const prefix = DOCUMENT_TYPE_PREFIX[documentType] ?? ''
  const formatted = documentType === 0 ? documentNumber : documentNumber.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return `${prefix}: ${formatted}`
}

// The canonical value document_number_is_valid/documentNumberError expect: plain digits for
// CC/CE, a NIT's own digits-dash-digit shape -- built from whatever's typed (or pasted) by
// stripping every non-digit and, for NIT, placing the dash once there are enough digits for it.
// Recomputed from scratch each time rather than edited incrementally, so a paste or a mid-string
// edit always lands on a well-formed value instead of compounding onto stale formatting.
export function canonicalDocumentNumber(documentType, input) {
  const digits = input.replace(/\D/g, '').slice(0, 10)
  if (documentType !== 0) return digits
  return digits.length > 9 ? `${digits.slice(0, 9)}-${digits.slice(9)}` : digits
}

// What the input shows while typing, DocumentNumberField's live-formatting display for a value
// already in its canonical form -- CC/CE get thousands dots; NIT's canonical value already
// carries its one dash, so there's nothing left to add.
export function maskDocumentNumber(documentType, value) {
  return documentType === 0 ? value : value.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
}

