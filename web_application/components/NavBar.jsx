import logo from '../assets/logo.png'

// onMenuClick is optional -- only authenticated screens get the trailing hamburger
// button (Login/SignUp don't have anything to put behind it yet).
export default function NavBar({ onMenuClick }) {
  return (
    <div className="nav-bar">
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
