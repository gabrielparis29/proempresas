import logo from '../assets/logo.png'

// onMenuClick, onBack and onHome are all optional -- only authenticated screens get the
// trailing hamburger button or a clickable brand, and only a screen reached by entering or
// resuming a process gets the leading back arrow (Login/SignUp have none of the three).
export default function NavBar({ onMenuClick, onBack, onHome }) {
  const brand = (
    <>
      <img src={logo} alt="" className="nav-bar-logo" />
      <span className="text-caption nav-bar-label">ProEmpresas</span>
    </>
  )
  return (
    <div className="nav-bar">
      {onBack && (
        <button type="button" className="nav-bar-back" onClick={onBack} aria-label="Volver">
          <i className="fi fi-rr-arrow-left" aria-hidden="true" />
        </button>
      )}
      {onHome ? (
        <button type="button" className="nav-bar-brand" onClick={onHome} aria-label="Ir al inicio">
          {brand}
        </button>
      ) : brand}
      {onMenuClick && (
        <button type="button" className="nav-bar-menu" onClick={onMenuClick} aria-label="Menú">
          <i className="fi fi-rr-menu-burger" aria-hidden="true" />
        </button>
      )}
    </div>
  )
}
