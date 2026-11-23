export default function Label({ children, mandatory = true }) {
  return (
    <span className="field-label text-body">
      {mandatory && <i className="fi fi-rr-asterik field-label-mark" aria-hidden="true" />}
      {children}
    </span>
  )
}