import logo from '../assets/logo.png'

// onMenuClick and onBack are both optional -- only authenticated screens get the trailing
// hamburger button, and only a screen reached by entering or resuming a process gets the
// leading back arrow (Login/SignUp/Home have neither).
export default function NavBar({ onMenuClick, onBack }) {
  return (
    <div className="nav-bar">
      {onBack && (
        <button type="button" className="nav-bar-back" onClick={onBack} aria-label="Volver">
          <i className="fi fi-rr-arrow-left" aria-hidden="true" />
        </button>
      )}
      <img src={logo} alt="" className="nav-bar-logo" />
      <span className="text-caption nav-bar-label">ProEmpresas</span>
      {onMenuClick && (
        <button type="button" className="nav-bar-menu" onClick={onMenuClick} aria-label="Menú">
          <i className="fi fi-rr-menu-burger" aria-hidden="true" />
        </button>
      )}
    </div>
  )
}
