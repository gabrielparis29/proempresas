export default function Label({ children, mandatory = true }) {
  return (
    <span className="field-label text-body">
      {mandatory && <span className="field-label-mark" aria-hidden="true" />}
      {children}
    </span>
  )
}