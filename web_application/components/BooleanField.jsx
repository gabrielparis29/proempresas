import { useId } from 'react'
import { motion } from 'motion/react'
import Label from './Label.jsx'
import { springTransition } from '../motion-presets.js'
import { isFulfilled } from '../field_fulfillment.js'

// Matches Figma's Boolean/BooleanItem (SI/NO pill pair) -- used for ¿Posee propiedad raíz?. No
// border to drop (its SI/NO pills already show their own selected state), so a fulfilled answer
// -- true or false both count, same as process_data_entries.fields_filled -- only clears the
// label's red dot.
export default function BooleanField({ label, mandatory = true, fulfilled, value, onChange }) {
  const pillId = useId()
  const done = mandatory && isFulfilled(value, fulfilled)
  return (
    <div className="field">
      <Label mandatory={mandatory && !done}>{label}</Label>
      <div className="boolean-field">
        <button
          type="button"
          className={`boolean-item${value === true ? ' boolean-item-selected' : ''}`}
          onClick={() => onChange(true)}
        >
          {value === true && <motion.span layoutId={pillId} className="boolean-item-pill" transition={springTransition} />}
          <span className="boolean-item-label">SI</span>
        </button>
        <button
          type="button"
          className={`boolean-item${value === false ? ' boolean-item-selected' : ''}`}
          onClick={() => onChange(false)}
        >
          {value === false && <motion.span layoutId={pillId} className="boolean-item-pill" transition={springTransition} />}
          <span className="boolean-item-label">NO</span>
        </button>
      </div>
    </div>
  )
}