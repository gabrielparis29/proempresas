const STEPS = [
  { key: 'cliente', label: 'Información del cliente' },
  { key: 'prestamo', label: 'Información del préstamo' },
  { key: 'financiera', label: 'Información financiera' },
]

// Shared by every Levantamiento data-entry screen -- financiera has no screen built yet, so it
// never gets a click handler regardless of onSelect.
export default function StepCounter({ active, onSelect }) {
  return (
    <div className="step-counter">
      {STEPS.map((step) => {
        const clickable = step.key !== 'financiera'
        const className = `step-item${step.key === active ? ' step-item-active' : ''}${!clickable ? ' step-item-disabled' : ''}`
        return clickable ? (
          <button key={step.key} type="button" className={className} onClick={() => onSelect(step.key)}>
            {step.label}
          </button>
        ) : (
          <div key={step.key} className={className}>{step.label}</div>
        )
      })}
    </div>
  )
}