const STEPS = [
  { key: 'cliente', label: 'Información del cliente' },
  { key: 'prestamo', label: 'Información del préstamo' },
  { key: 'financiera', label: 'Información financiera' },
  { key: 'acta', label: 'Acta de visita' },
]

// Shared by every Levantamiento data-entry screen -- all 4 tabs have a real screen now, so every
// step is clickable.
export default function StepCounter({ active, onSelect }) {
  return (
    <div className="step-counter">
      {STEPS.map((step) => (
        <button
          key={step.key}
          type="button"
          className={`step-item${step.key === active ? ' step-item-active' : ''}`}
          onClick={() => onSelect(step.key)}
        >
          {step.label}
        </button>
      ))}
    </div>
  )
}