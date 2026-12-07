import { AnimatePresence, motion } from 'motion/react'
import { panelSpring } from '../motion-presets.js'

// The hamburger's actual destination -- account info, Cerrar sesión, and the legal notice.
// Closing is click-on-backdrop only (no X button in the design yet); logging out is the one
// explicit action here, so it's the only thing styled as a button.
export default function SideMenu({ open, user, onClose, onLogout }) {
  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="side-menu-overlay"
          onClick={(event) => { if (event.target === event.currentTarget) onClose() }}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.18 }}
        >
          <motion.div
            className="side-menu-panel"
            initial={{ x: '100%' }}
            animate={{ x: 0 }}
            exit={{ x: '100%' }}
            transition={panelSpring}
          >
            <div className="side-menu-account">
              <div className="side-menu-avatar">
                <i className="fi fi-rr-user" aria-hidden="true" />
              </div>
              <div className="side-menu-account-info">
                <span className="text-heading">{user.name}</span>
                <span className="text-body-small text-muted">{user.tier.description}</span>
              </div>
            </div>

            <div className="divider" />

            <button type="button" className="btn-danger" onClick={onLogout}>
              <i className="fi fi-rr-sign-out-alt" aria-hidden="true" />
              Cerrar sesión
            </button>

            <p className="side-menu-disclaimer text-caption text-muted">
              © {new Date().getFullYear()} ProEmpresas. Todos los derechos reservados. El tratamiento
              de los datos personales de clientes y usuarios en esta plataforma está sujeto a la Ley
              1581 de 2012 y el Decreto 1377 de 2013 de Colombia sobre protección de datos personales.
              El acceso no autorizado o el uso indebido de esta información está prohibido.
            </p>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
