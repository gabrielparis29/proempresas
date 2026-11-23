// A single box in a PIN entry row. `active` is the Figma "Focus" variant, otherwise "Inactive".
export default function PINDigit({ active, filled, size = 'responsive' }) {
  return (
    <div className={`pin-digit pin-digit-${size}${active ? ' pin-digit-focus' : ''}`}>
      {filled && <span className="pin-digit-dot" aria-hidden="true" />}
    </div>
  )
}