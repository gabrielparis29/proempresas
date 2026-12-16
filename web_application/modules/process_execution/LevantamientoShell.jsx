import { useRef, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import NavBar from '../../components/NavBar.jsx'
import BackButton from '../../components/BackButton.jsx'
import StepCounter from '../../components/StepCounter.jsx'
import SaveStatus from '../../components/SaveStatus.jsx'
import { progressColor } from '../../completion_color.js'
import InformacionClienteScreen from './InformacionClienteScreen.jsx'
import InformacionPrestamoScreen from './InformacionPrestamoScreen.jsx'
import InformacionFinancieraScreen from './InformacionFinancieraScreen.jsx'

// A bit softer/slower than collapseTransition (built for height-based collapse/expand, not a
// crossfade) -- a plain opacity swap at that duration read as an abrupt cut rather than a fade.
const stepTransition = { duration: 0.32, ease: [0.4, 0, 0.2, 1] }

// NavBar, the data-header (process name, client name, % completo, Generar Acta) and StepCounter
// used to be re-rendered by whichever of the 3 screens below was mounted -- switching steps
// unmounted the old one and mounted the new one from scratch, so this chrome flashed/reloaded
// along with the rest even though it's identical across all three. Owning it here once, and only
// crossfading the step-specific content, avoids that.
//
// completionPercent/completionSections (and, prestamo-only, mortgageRequired) are already the same
// global value regardless of which step reads them (process_data_entries.compute_completion
// returns one combined tree for the whole instance) -- each screen just reports its own fetch/save
// results up through onCompletionChange instead of keeping its own copy. clientName is the one
// genuinely step-owned value shown here (Datos básicos is where it's actually edited), reported the
// same way so the header keeps updating live while on that step and simply keeps its last value
// otherwise. handleGenerarActaClick/handleSave both stay with whichever screen is mounted (each
// needs that screen's own state -- completionSections-driven highlighting for the first, the
// screen's own dirty fields for the second), handed up through a ref instead. The autosave status
// row (.action-zone) is kept out of the crossfaded area the same way the header is: it's own
// internal fade (SaveStatus) would otherwise replay every time a step remounts, reading as the
// save state itself resetting rather than just the accordions changing underneath it.
export default function LevantamientoShell({ instance, subprocessId, step, token, onBack, onHome, onSelectStep, onInstanceCreated, redirectError, pendingHighlight }) {
  const [completionSections, setCompletionSections] = useState({})
  const [completionPercent, setCompletionPercent] = useState(0)
  const [mortgageRequired, setMortgageRequired] = useState(false)
  const [clientName, setClientName] = useState(instance.client.client_name || '')
  const [saveStatus, setSaveStatus] = useState({ dirty: false, saving: false, error: '' })
  const generarActaRef = useRef(null)
  const saveRef = useRef(null)

  function handleCompletionChange(sections, percent) {
    setCompletionSections(sections)
    setCompletionPercent(percent)
  }

  // A process created straight from desktop (no Primer contacto) doesn't exist yet until
  // Información del cliente's first autosave -- Información financiera/préstamo both assume an
  // instance already exists, so they stay out of reach until onInstanceCreated reports the real
  // one back up and this flips to false.
  const isDraft = !instance.process_instance_id
  const disabledSteps = isDraft ? ['prestamo', 'financiera'] : []
  function handleStepSelect(nextStep) {
    if (disabledSteps.includes(nextStep)) return
    // Leaving mid-edit unmounts the current step, which cancels its pending autosave (the
    // debounce effect's own cleanup) before it ever fires -- flushing here, through the same ref
    // SaveStatus's Retry button already uses, is what actually saves that last edit instead of
    // silently dropping it.
    if (saveStatus.dirty) saveRef.current?.()
    onSelectStep(nextStep)
  }

  function handleBack() {
    if (saveStatus.dirty) saveRef.current?.()
    onBack()
  }

  function handleHome() {
    if (saveStatus.dirty) saveRef.current?.()
    onHome()
  }

  const bodyProps = {
    instance, subprocessId, token, onSelectStep, completionSections,
    onCompletionChange: handleCompletionChange, generarActaRef,
    onSaveStatusChange: setSaveStatus, saveRef, onInstanceCreated,
  }

  let body
  if (step === 'prestamo') {
    body = <InformacionPrestamoScreen {...bodyProps} pendingHighlight={pendingHighlight} onMortgageRequiredChange={setMortgageRequired} />
  } else if (step === 'financiera') {
    body = <InformacionFinancieraScreen {...bodyProps} pendingHighlight={pendingHighlight} />
  } else {
    body = <InformacionClienteScreen {...bodyProps} redirectError={redirectError} pendingHighlight={pendingHighlight} onClientNameChange={setClientName} />
  }

  return (
    <div className="data-entry-page">
      <NavBar onHome={handleHome} />
      <div className="screen-wide data-entry-screen">
        <div className="data-header">
          <div className="data-header-title">
            <BackButton onBack={handleBack} />
            <span className="text-heading data-header-process">{instance.process.name}</span>
            <span className="text-body text-muted data-header-client">{clientName || 'Desconocido'}</span>
          </div>
          <div className="data-header-actions">
            <div className="data-header-generar">
              <span
                className="data-header-percent"
                style={{ color: progressColor(completionPercent) }}
              >
                {completionPercent}%
              </span>
              <button
                type="button"
                className={`btn-primary btn-generar-acta${completionPercent < 100 ? ' btn-primary-muted' : ''}`}
                onClick={() => generarActaRef.current?.()}
              >
                <i className="fi fi-rr-file-pdf" aria-hidden="true" />
                Generar
              </button>
            </div>
          </div>
        </div>

        <div className="action-zone">
          <SaveStatus dirty={saveStatus.dirty} saving={saveStatus.saving} error={saveStatus.error} onRetry={() => saveRef.current?.()} />
        </div>

        <StepCounter
          active={step}
          onSelect={handleStepSelect}
          completionSections={completionSections}
          mortgageRequired={mortgageRequired}
          disabledSteps={disabledSteps}
        />

        <div className="subtabs-transition">
          <AnimatePresence initial={false}>
            <motion.div
              key={step}
              className="subtabs-transition-panel"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={stepTransition}
            >
              {body}
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </div>
  )
}
