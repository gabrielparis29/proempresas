import { useId } from 'react'
import { motion } from 'motion/react'
import Label from './Label.jsx'
import { springTransition } from '../motion-presets.js'

// Matches Figma's Boolean/BooleanItem (SI/NO pill pair) -- used for ¿Posee propiedad raíz?.
export default function BooleanField({ label, mandatory = true, value, onChange }) {
  const pillId = useId()
  return (
    <div className="field">
      <Label mandatory={mandatory}>{label}</Label>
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