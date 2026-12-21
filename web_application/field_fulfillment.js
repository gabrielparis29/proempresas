// Shared by every Label + field-input component: a mandatory field drops its red dot and its
// border once its value satisfies whatever makes it worth having -- plain non-blank by default
// (mirrors process_data_entries.fields_filled: present and non-blank, not just truthy, so a
// boolean false still counts), or one of the stricter checks below for a field type with its own
// minimum shape (nombre, correo, dirección).
export function isFulfilled(value, fulfilled) {
  if (fulfilled !== undefined) return fulfilled
  return value !== undefined && value !== null && String(value).trim() !== ''
}

// Mirrors patch_models.EMAIL_PATTERN.
export const EMAIL_PATTERN = /^[^@\s]+@[^@\s]+\.[^@\s]+$/

// A name: at least two words, and the second one more than a single letter (rules out an initial
// standing in for a real surname, e.g. "Juan A").
export function nameFulfilled(value) {
  if (!value) return false
  const words = value.trim().split(/\s+/)
  return words.length >= 2 && words[1].length > 1
}

export function emailFulfilled(value) {
  return !!value && EMAIL_PATTERN.test(value)
}

// A Colombian address: long enough to be real, and carrying the "#" a Carrera/Calle number always
// has (e.g. "Carrera 7 # 12-34").
export function addressFulfilled(value) {
  return !!value && value.trim().length >= 5 && value.includes('#')
}
