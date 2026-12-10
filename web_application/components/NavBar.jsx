import logo from '../assets/logo.png'

// onMenuClick and onHome are both optional -- only authenticated screens get the trailing
// hamburger button or a clickable brand (Login/SignUp have neither). The way back out of a
// screen lives beside that screen's own title instead of here -- see BackButton.
export default function NavBar({ onMenuClick, onHome }) {
  const brand = (
    <>
      <img src={logo} alt="" className="nav-bar-logo" />
      <span className="text-caption nav-bar-label">ProEmpresas</span>
    </>
  )
  return (
    <div className="nav-bar">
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
