// Which required sections belong to each Levantamiento step, left to right -- the same grouping
// StepCounter uses for its own per-tab "X/Y" badge, and Generar Acta's early-click redirect (below)
// reuses to find the most leftward step that still needs something. mortgageRequired swaps
// Codeudores (personal_guarantees) for Garantía - Bien Inmueble (property_guarantee) in
// Información del préstamo, the same way process_data_entries.compute_completion's own weighting
// does once Codeudores recomendados' own Hipoteca case applies.
export function requiredSectionsByStep(mortgageRequired) {
  return [
    { step: 'cliente', sections: ['basic_data', 'qualitative_report', 'activity_photos'] },
    // co_debtors (Información Codeudores, the XLSX) lives under this screen's own Codeudores
    // accordion, not Información financiera -- grouped with the step that actually has its
    // control, so an incomplete one never points somewhere with no way to fix it.
    { step: 'prestamo', sections: ['loan_conditions', mortgageRequired ? 'property_guarantee' : 'personal_guarantees', 'co_debtors'] },
    { step: 'financiera', sections: ['risk_bureau_queries', 'financial_information'] },
  ]
}

// The required sections still incomplete, grouped by step -- only steps with at least one, left
// to right in the same order as the tabs themselves.
export function missingSectionsByStep(completionSections, mortgageRequired) {
  return requiredSectionsByStep(mortgageRequired)
    .map(({ step, sections }) => ({ step, sections: sections.filter((key) => !completionSections[key]) }))
    .filter(({ sections }) => sections.length > 0)
}

// Which accordion a given section's own fields actually live in -- co_debtors (the XLSX) has no
// accordion of its own; it's part of Codeudores (personal_guarantees)'s own sub-tabs.
export function accordionKeyFor(section) {
  return section === 'co_debtors' ? 'personal_guarantees' : section
}

// Generar Acta clicked before everything required is done: where to send the user (the most
// leftward step with something missing), which one of that step's own sections to open and flash
// first, and whether that's the only thing left anywhere or there's more besides. null once
// nothing at all is missing -- Generar Acta proceeds as usual.
export function findGenerarActaTarget(completionSections, mortgageRequired) {
  const missing = missingSectionsByStep(completionSections, mortgageRequired)
  if (missing.length === 0) return null
  const totalMissing = missing.reduce((sum, { sections }) => sum + sections.length, 0)
  const [{ step, sections }] = missing
  return { step, section: sections[0], moreLeft: totalMissing > 1 }
}
