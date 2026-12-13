import useArrowKeyTabs from './useArrowKeyTabs.js'
import { requiredSectionsByStep, sectionFilled } from '../required_sections.js'

const LABELS = {
  cliente: 'Información del cliente',
  prestamo: 'Información del préstamo',
  financiera: 'Información financiera',
}

// Shared by every Levantamiento data-entry screen -- every step is clickable, except one in
// disabledSteps (a brand-new instance still being created on desktop can't jump ahead to
// Información financiera/préstamo before Información del cliente has saved anything). Acta de
// visita isn't one of these tabs: it's reached through the Generar Acta button in the header
// instead. mortgageRequired (only Información del préstamo ever passes it) swaps which section
// this own tab's own "X/Y" counts, the same way required_sections.js's shared grouping does
// everywhere else.
export default function StepCounter({ active, onSelect, completionSections = {}, mortgageRequired = false, disabledSteps = [] }) {
  const steps = requiredSectionsByStep(mortgageRequired)
  useArrowKeyTabs(steps.map((step) => step.step), active, onSelect)

  return (
    <div className="step-counter">
      {steps.map(({ step, sections }) => {
        const filled = sections.filter((key) => sectionFilled(completionSections, key)).length
        const complete = filled === sections.length
        const disabled = disabledSteps.includes(step)
        return (
          <button
            key={step}
            type="button"
            disabled={disabled}
            className={`step-item${complete ? ' step-item-complete' : ''}${step === active ? ' step-item-active' : ''}${disabled ? ' step-item-disabled' : ''}`}
            onClick={() => onSelect(step)}
          >
            {/* Same check-badge as AccordionSection's own, reused here for the same completed look. */}
            <span className={`accordion-badge${complete ? ' accordion-badge-complete' : ''}`}>
              <i className="fi fi-rr-check" aria-hidden="true" />
            </span>
            {LABELS[step]}
            {sections.length > 1 && (
              <span className={`step-item-progress${complete ? ' step-item-progress-complete' : ''}`}>
                {filled}/{sections.length}
              </span>
            )}
          </button>
        )
      })}
    </div>
  )
}
