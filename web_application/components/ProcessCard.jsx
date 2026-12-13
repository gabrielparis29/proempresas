// symbolIcon (Crear: the process catalog, an icon) or symbolNumber (Pendientes/Historial:
// a position badge, a plain number) -- pass exactly one. onClick is optional -- only a
// process with somewhere to go (so far just Crear usuario) is clickable.
export default function ProcessCard({ symbolIcon, symbolNumber, title, subtitle, onClick }) {
  const Tag = onClick ? 'button' : 'div'
  return (
    <Tag
      type={onClick ? 'button' : undefined}
      className={`process-card${onClick ? ' process-card-clickable' : ''}`}
      onClick={onClick}
    >
      <span className="process-symbol">
        {symbolIcon ? <i className={`fi ${symbolIcon}`} aria-hidden="true" /> : symbolNumber}
      </span>
      <div className="process-card-text">
        <span className="text-body-bold process-card-title">{title}</span>
        <span className="text-body-small text-muted process-card-subtitle">{subtitle}</span>
      </div>
    </Tag>
  )
}

