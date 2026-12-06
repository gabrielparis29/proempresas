import useArrowKeyTabs from './useArrowKeyTabs.js'
import { requiredSectionsByStep } from '../required_sections.js'

const LABELS = {
  cliente: 'Información del cliente',
  prestamo: 'Información del préstamo',
  financiera: 'Información financiera',
}

// Shared by every Levantamiento data-entry screen -- every step is clickable. Acta de visita
// isn't one of these tabs: it's reached through the Generar Acta button in the header instead.
// mortgageRequired (only Información del préstamo ever passes it) swaps which section this own
// tab's own "X/Y" counts, the same way required_sections.js's shared grouping does everywhere else.
export default function StepCounter({ active, onSelect, completionSections = {}, mortgageRequired = false }) {
  const steps = requiredSectionsByStep(mortgageRequired)
  useArrowKeyTabs(steps.map((step) => step.step), active, onSelect)

  return (
    <div className="step-counter">
      {steps.map(({ step, sections }) => {
        const filled = sections.filter((key) => completionSections[key]).length
        return (
          <button
            key={step}
            type="button"
            className={`step-item${step === active ? ' step-item-active' : ''}`}
            onClick={() => onSelect(step)}
          >
            {LABELS[step]}
            {sections.length > 1 && <span className="step-item-progress">{filled}/{sections.length}</span>}
          </button>
        )
      })}
    </div>
  )
}
