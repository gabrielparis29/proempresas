// symbolIcon (Crear: the process catalog, an icon) or symbolNumber (Pendientes/Historial:
// a position badge, a plain number) -- pass exactly one. onClick is optional -- only a
// process with somewhere to go (so far just Crear usuario) is clickable. disabled forces the
// card inert (e.g. Crear's own tier requires a viewport you're not on) regardless of onClick.
export default function ProcessCard({ symbolIcon, symbolNumber, title, subtitle, onClick, disabled }) {
  const clickable = !disabled && onClick
  const Tag = clickable ? 'button' : 'div'
  return (
    <Tag
      type={clickable ? 'button' : undefined}
      className={`process-card${clickable ? ' process-card-clickable' : ''}${disabled ? ' process-card-disabled' : ''}`}
      onClick={clickable ? onClick : undefined}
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

