import { AnimatePresence, motion } from 'motion/react'
import TextField from './TextField.jsx'
import SelectField from './SelectField.jsx'
import DateField from './DateField.jsx'
import DocumentNumberField from './DocumentNumberField.jsx'
import PhoneField from './PhoneField.jsx'
import CurrencyField from './CurrencyField.jsx'
import { titleCase } from '../text_format.js'

// Generic repeating-group editor for family/sector/commercial references and codeudores -- the
// Patch models backing them are all a flat dict[string, fields], just with different field
// lists, so one component covers all of them. entries is that same dict (client-generated uuid
// keys); onChange replaces the whole dict.
//
// A select field starts at null, not its first option: a native <select> always shows some
// option as chosen (it can't render "nothing picked" the way a text input can), so an untouched
// field looks filled in even though it isn't yet -- defaulting the state to that same first
// option looked like the fix, but one of these selects (user_document_type, on guarantors) is
// cross-validated against its paired text field's format (check_document_numbers), so handing
// the backend a real document type with a still-blank number turns "save what I've filled in so
// far" into a hard 422 for the whole PATCH. Leaving it null avoids that; the visual mismatch on
// an untouched select is the smaller problem.
function emptyEntryFor(fields) {
  const entry = {}
  for (const field of fields) entry[field.key] = field.type === 'select' ? null : ''
  return entry
}

// Mirrors process_data_entries.SELF_GUARANTEE_KINSHIP_ID / PERSONAL_GUARANTEE_TYPE_ID -- a
// codeudor card for the client's own signature always pairs with exactly this type, the same
// pairing the backend itself enforces on save.
export const SELF_GUARANTEE_KINSHIP_ID = 14
export const PERSONAL_GUARANTEE_TYPE_ID = 2

// A field's options/disabled/locked can each be the plain value every card shares, or a function
// of that card's own entry -- e.g. Tipo de codeudor only offers Personal, and only disables
// itself locked to it, on a card whose Vínculo is the client's own signature.
function resolve(prop, entry) {
  return typeof prop === 'function' ? prop(entry) : prop
}

export default function ReferenceList({ entries, onChange, fields, itemLabel, selfGuaranteeIdentity }) {
  function updateEntry(id, key, value) {
    const patch = { [key]: value }
    if (key === 'personal_guarantee_kinship_id') {
      if (value === SELF_GUARANTEE_KINSHIP_ID) {
        patch.personal_guarantee_type_id = PERSONAL_GUARANTEE_TYPE_ID
        // A self-guarantee card is always the client's own identity, never a free choice -- the
        // same values the backend's own template generation would have used.
        if (selfGuaranteeIdentity) Object.assign(patch, selfGuaranteeIdentity)
      } else if (entries[id].personal_guarantee_type_id === PERSONAL_GUARANTEE_TYPE_ID) {
        // Personal only ever pairs with Firma personal -- moving Vínculo away from it must clear
        // the now-invalid Personal value, or the backend rejects the save (and the <select>, with
        // no matching option left, would silently show its first option instead of the real state).
        patch.personal_guarantee_type_id = null
      }
    }
    onChange({ ...entries, [id]: { ...entries[id], ...patch } })
  }

  function removeEntry(id) {
    // null, not just omitted -- the backend applies this as an RFC 7396 merge-patch, where only an
    // explicit null for the key deletes it; dropping it from the object here would instead leave
    // the card untouched in storage; it comes right back on the next save or reload.
    onChange({ ...entries, [id]: null })
  }

  function addEntry() {
    onChange({ ...entries, [crypto.randomUUID()]: emptyEntryFor(fields) })
  }

  return (
    <>
      <AnimatePresence>
      {Object.entries(entries).filter(([, entry]) => entry).map(([id, entry], index) => (
        <motion.div
          key={id}
          className="reference-card"
          layout
          initial={{ opacity: 0, scale: 0.97 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0, scale: 0.97, transition: { duration: 0.15 } }}
          transition={{ duration: 0.2 }}
        >
          <div className="reference-card-top">
            <span className="reference-card-label text-body-small">{itemLabel ? `${itemLabel} ${index + 1}` : ''}</span>
            {entry.personal_guarantee_kinship_id !== SELF_GUARANTEE_KINSHIP_ID && (
              // Firma personal stands for the client's own signature -- not a third party someone
              // added and can just as easily remove again. Switching Vínculo away from it is the
              // only way out, same as the fields it locks in alongside this one.
              <button type="button" className="reference-remove" onClick={() => removeEntry(id)} aria-label="Quitar referencia">
                <i className="fi fi-rr-cross-small" aria-hidden="true" />
              </button>
            )}
          </div>
          <div className="field-grid">
            {fields.map((field) => (
              <div key={field.key} className={field.fullWidth ? 'field-grid-full' : undefined}>
                {field.type === 'select' ? (
                  <SelectField
                    label={field.label}
                    placeholder={field.placeholder}
                    value={entry[field.key] ?? ''}
                    onChange={(event) => updateEntry(id, field.key, Number(event.target.value))}
                    options={resolve(field.options, entry)}
                    disabled={resolve(field.disabled, entry)}
                    locked={resolve(field.locked, entry)}
                  />
                ) : field.type === 'date' ? (
                  <DateField
                    label={field.label}
                    value={entry[field.key] ?? ''}
                    onChange={(event) => updateEntry(id, field.key, event.target.value)}
                  />
                ) : field.type === 'document-number' ? (
                  // Masked like any other document number -- its type lives on the same card,
                  // in the sibling field the backend's own PersonalGuaranteePatch pairs it with.
                  <DocumentNumberField
                    label={field.label}
                    placeholder={field.placeholder}
                    documentType={entry.user_document_type}
                    value={entry[field.key] ?? ''}
                    onChange={(value) => updateEntry(id, field.key, value)}
                    disabled={resolve(field.disabled, entry)}
                  />
                ) : field.type === 'phone' ? (
                  <PhoneField
                    label={field.label}
                    placeholder={field.placeholder}
                    value={entry[field.key] ?? ''}
                    onChange={(value) => updateEntry(id, field.key, value)}
                  />
                ) : field.type === 'currency' ? (
                  <CurrencyField
                    label={field.label}
                    placeholder={field.placeholder ?? '0'}
                    value={entry[field.key] ?? ''}
                    onChange={(value) => updateEntry(id, field.key, value)}
                  />
                ) : (
                  <TextField
                    label={field.label}
                    type={field.type === 'number' ? 'number' : 'text'}
                    placeholder={field.placeholder}
                    value={entry[field.key] ?? ''}
                    onChange={(event) => {
                      const raw = event.target.value
                      const value = field.type === 'number' ? Number(raw) : field.titleCase ? titleCase(raw) : raw
                      updateEntry(id, field.key, value)
                    }}
                    disabled={resolve(field.disabled, entry)}
                    fulfilled={field.fulfilled ? field.fulfilled(entry[field.key]) : undefined}
                  />
                )}
              </div>
            ))}
          </div>
        </motion.div>
      ))}
      </AnimatePresence>
      <button type="button" className="reference-add" onClick={addEntry} aria-label="Agregar referencia">
        <i className="fi fi-rr-plus" aria-hidden="true" />
      </button>
    </>
  )
}