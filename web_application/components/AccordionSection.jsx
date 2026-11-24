// Matches Figma's per-section component (DesktopDatosBasicosCliente, DesktopInformeCualitativo,
// etc.): a check-badge that fills in brand-500 once the section's own data is complete (per
// completion.sections, the same flags compute_completion already reports), a title, and a caret
// that flips when open. Every such section on the Información Cliente/Préstamo screens uses this
// shell. complete is left undefined (not false) for the 3 Garantía sections, which aren't part
// of completion.percent and show no badge at all in the design -- only a title and caret.
export default function AccordionSection({ title, complete, open, onToggle, children }) {
  return (
    <div className={`accordion${open ? ' accordion-open' : ''}`}>
      <button type="button" className="accordion-header" onClick={onToggle}>
        <span className="accordion-title">
          {complete !== undefined && (
            <span className={`accordion-badge${complete ? ' accordion-badge-complete' : ''}`}>
              <i className="fi fi-rr-check" aria-hidden="true" />
            </span>
          )}
          <span className="text-body">{title}</span>
        </span>
        <i className={`fi fi-rr-caret-right accordion-caret${open ? ' accordion-caret-open' : ''}`} aria-hidden="true" />
      </button>
      {open && <div className="accordion-body">{children}</div>}
    </div>
  )
}