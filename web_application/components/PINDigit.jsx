import { motion } from 'motion/react'
import { springTransition } from '../motion-presets.js'

// A single box in a PIN entry row. `active` is the Figma "Focus" variant, otherwise "Inactive".
export default function PINDigit({ active, filled, size = 'responsive' }) {
  return (
    <div className={`pin-digit pin-digit-${size}${active ? ' pin-digit-focus' : ''}`}>
      {filled && (
        <motion.span
          className="pin-digit-dot"
          aria-hidden="true"
          initial={{ scale: 0 }}
          animate={{ scale: 1 }}
          transition={springTransition}
        />
      )}
    </div>
  )
}