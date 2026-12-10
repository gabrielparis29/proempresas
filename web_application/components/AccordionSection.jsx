import { useEffect, useRef } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { collapseTransition, collapseVariants } from '../motion-presets.js'

// Matches Figma's per-section component (DesktopDatosBasicosCliente, DesktopInformeCualitativo,
// etc.): a check-badge that fills in brand-500 once the section's own data is complete (per
// completion.sections, the same flags compute_completion already reports), a title, and a caret
// that flips when open. Every such section on the Información Cliente/Préstamo screens uses this
// shell. complete is left undefined (not false) for a section that isn't currently required
// (required_sections.js) -- those show no badge at all until they're actually filled in, instead
// of an empty badge implying something is owed.
// progress is [filled, total] fields -- shown as "7/12" next to the title, including a section
// whose total is 1 (Información Financiera's single required file shows "0/1"/"1/1"). count is a
// plain number instead, for a repeating list with no fixed total -- Fotos de la actividad,
// Referencias and Codeudores show how many items are there, not a fraction of some target.
// highlighted is Generar Acta's own "here's what's still missing" cue, clicked before everything
// required is done: scrolls itself into view and flashes its border red for a moment, the native
// way (scrollIntoView, a plain CSS animation) rather than a bespoke overlay or toast.
// mandatory (default true) is unrelated to complete/count -- it's whether this section currently
// counts toward completion.percent at all (Garantía - Bien Inmueble vs. Codeudores swap places
// here depending on mortgageRequired). A non-mandatory title is dimmed regardless of whether it's
// filled in; complete still drives the badge and the brand-colored hover/open look either way.
export default function AccordionSection({ title, mandatory = true, complete, progress, count, open, onToggle, highlighted, children }) {
  const rootRef = useRef(null)
  useEffect(() => {
    if (highlighted) rootRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }, [highlighted])

  return (
    <div ref={rootRef} className={`accordion${open ? ' accordion-open' : ''}${highlighted ? ' accordion-highlight' : ''}`}>
      <button type="button" className="accordion-header" onClick={onToggle}>
        <span className="accordion-title">
          {complete !== undefined && (
            <span className={`accordion-badge${complete ? ' accordion-badge-complete' : ''}`}>
              <i className="fi fi-rr-check" aria-hidden="true" />
            </span>
          )}
          <span
            className={`text-body${complete === true ? ' accordion-title-complete' : ''}${mandatory ? '' : ' accordion-title-dim'}`}
          >
            {title}
          </span>
          {progress && (
            <span className={`accordion-progress${complete ? ' accordion-progress-complete' : ''}`}>
              {progress[0]}/{progress[1]}
            </span>
          )}
          {count !== undefined && (
            <span className={`accordion-progress${complete ? ' accordion-progress-complete' : ''}`}>{count}</span>
          )}
        </span>
        <i className={`fi fi-rr-caret-right accordion-caret${open ? ' accordion-caret-open' : ''}`} aria-hidden="true" />
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            key="body"
            initial="collapsed"
            animate="open"
            exit="collapsed"
            variants={collapseVariants}
            transition={collapseTransition}
            style={{ overflow: 'hidden' }}
          >
            <div className="accordion-body">{children}</div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}