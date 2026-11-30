const STEPS = [
  { key: 'cliente', label: 'Información del cliente' },
  { key: 'prestamo', label: 'Información del préstamo' },
  { key: 'financiera', label: 'Información financiera' },
]

// Shared by every Levantamiento data-entry screen -- every step is clickable. Acta de visita
// isn't one of these tabs: it's reached through the Generar Acta button in the header instead,
// gated on completion the same way the tabs never were.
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