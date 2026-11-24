// Mirrors application_backend/document_numbers.py: NIT (0) is 9 digits, a hyphen and one
// check digit; CC and CE (1, 2) are 1 to 10 digits. Shared by any screen that collects a
// document number -- CreateUserScreen (a new Ejecutivo) and PrimerContactoScreen (a client).
export const DOCUMENT_TYPES = [
  { value: 0, label: 'NIT' },
  { value: 1, label: 'C.C' },
  { value: 2, label: 'C.E' },
]

const NIT_PATTERN = /^\d{9}-\d$/
const PERSON_PATTERN = /^\d{1,10}$/

export function documentNumberError(documentType, documentNumber) {
  if (!documentNumber) return null
  const valid = (documentType === 0 ? NIT_PATTERN : PERSON_PATTERN).test(documentNumber)
  if (valid) return null
  return documentType === 0 ? 'Formato esperado: 123456789-0' : 'Solo dígitos, máximo 10.'
}

const DOCUMENT_TYPE_PREFIX = { 0: 'NIT', 1: 'CC', 2: 'CE' }

// "CC: 1.007.401.573" -- thousands dots on the plain CC/CE digit count. Not applied to NIT,
// which already has its own fixed 123456789-0 shape.
export function formatDocumentNumber(documentType, documentNumber) {
  const prefix = DOCUMENT_TYPE_PREFIX[documentType] ?? ''
  const formatted = documentType === 0 ? documentNumber : documentNumber.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return `${prefix}: ${formatted}`
}

