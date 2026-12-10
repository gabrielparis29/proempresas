// The way back out of a screen, placed beside its own main title instead of in NavBar. Renders
// nothing without onBack, same as NavBar's old back arrow did.
export default function BackButton({ onBack }) {
  if (!onBack) return null
  return (
    <button type="button" className="back-button" onClick={onBack} aria-label="Volver">
      <i className="fi fi-rr-angle-small-left" aria-hidden="true" />
    </button>
  )
}
