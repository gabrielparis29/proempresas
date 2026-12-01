// Each tab's own mandatory sections (process_data_entries.REQUIRED_SECTION_WEIGHTS, minus the
// other tabs' keys) -- how many of them completion.sections already reports true decides this
// tab's own "2/3". A tab with only one is shown with no number: the same rule AccordionSection
// applies to a single-field section (its own checkmark already says it all).
const STEPS = [
  { key: 'cliente', label: 'Información del cliente', sections: ['basic_data', 'qualitative_report', 'activity_photos'] },
  { key: 'prestamo', label: 'Información del préstamo', sections: ['loan_conditions', 'personal_guarantees'] },
  { key: 'financiera', label: 'Información financiera', sections: ['risk_bureau_queries', 'financial_information'] },
]

// Shared by every Levantamiento data-entry screen -- every step is clickable. Acta de visita
// isn't one of these tabs: it's reached through the Generar Acta button in the header instead,
// gated on completion the same way the tabs never were.
export default function StepCounter({ active, onSelect, completionSections = {} }) {
  return (
    <div className="step-counter">
      {STEPS.map((step) => {
        const filled = step.sections.filter((key) => completionSections[key]).length
        return (
          <button
            key={step.key}
            type="button"
            className={`step-item${step.key === active ? ' step-item-active' : ''}`}
            onClick={() => onSelect(step.key)}
          >
            {step.label}
            {step.sections.length > 1 && <span className="step-item-progress">{filled}/{step.sections.length}</span>}
          </button>
        )
      })}
    </div>
  )
}
