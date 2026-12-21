// Which required sections belong to each Levantamiento step, left to right -- the same grouping
// StepCounter uses for its own per-tab "X/Y" badge, and Generar Acta's early-click redirect (below)
// reuses to find the most leftward step that still needs something.
export function requiredSectionsByStep() {
  return [
    { step: 'cliente', sections: ['basic_data', 'qualitative_report', 'activity_photos'] },
    { step: 'prestamo', sections: ['loan_conditions', 'personal_guarantees'] },
    { step: 'financiera', sections: ['risk_bureau_queries', 'financial_information'] },
  ]
}

// Whether a required section counts as filled. Codeudores' own two sub-tabs -- Información
// básica (personal_guarantees) and Información financiera de codeudores (the XLSX, co_debtors) --
// are tracked separately by compute_completion but shown as the one "Codeudores" slot everywhere
// here, so personal_guarantees only counts once both are done.
export function sectionFilled(completionSections, key) {
  if (key === 'personal_guarantees') return !!completionSections.personal_guarantees && !!completionSections.co_debtors
  return !!completionSections[key]
}

// The required sections still incomplete, grouped by step -- only steps with at least one, left
// to right in the same order as the tabs themselves.
export function missingSectionsByStep(completionSections) {
  return requiredSectionsByStep()
    .map(({ step, sections }) => ({ step, sections: sections.filter((key) => !sectionFilled(completionSections, key)) }))
    .filter(({ sections }) => sections.length > 0)
}

// Generar Acta clicked before everything required is done: where to send the user (the most
// leftward step with something missing), which one of that step's own sections to open and flash
// first, and whether that's the only thing left anywhere or there's more besides. null once
// nothing at all is missing -- Generar Acta proceeds as usual.
export function findGenerarActaTarget(completionSections) {
  const missing = missingSectionsByStep(completionSections)
  if (missing.length === 0) return null
  const totalMissing = missing.reduce((sum, { sections }) => sum + sections.length, 0)
  const [{ step, sections }] = missing
  return { step, section: sections[0], moreLeft: totalMissing > 1 }
}
