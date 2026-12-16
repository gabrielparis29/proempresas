import { useEffect, useState } from 'react'
import { apiFetch } from '../../api.js'
import NavBar from '../../components/NavBar.jsx'
import AccountSelector from '../../components/AccountSelector.jsx'
import PINInput from '../../components/PINInput.jsx'

const ERROR_MESSAGES = {
  invalid_credentials: 'Usuario o PIN incorrecto.',
  account_locked: 'Cuenta bloqueada por intentos fallidos. Intenta de nuevo más tarde.',
  user_not_active: 'Este usuario no está activo.',
}

const LAST_USER_KEY = 'proempresas.lastUserId'

function rememberUser(userId) {
  try {
    localStorage.setItem(LAST_USER_KEY, userId)
  } catch {
    // Private browsing or blocked storage -- the account just won't be pre-selected next time.
  }
}

function lastUsedUserId() {
  try {
    return localStorage.getItem(LAST_USER_KEY)
  } catch {
    return null
  }
}

export default function LoginScreen({ onLogin, idleLoggedOut }) {
  const [options, setOptions] = useState([])
  const [userId, setUserId] = useState('')
  const [pin, setPin] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    apiFetch('/auth/sign-in-options')
      .then((page) => {
        setOptions(page.items)
        const remembered = page.items.find((option) => option.user_id === lastUsedUserId())
        if (remembered) setUserId(remembered.user_id)
      })
      .catch(() => setError('No se pudo cargar la lista de usuarios.'))
  }, [])

  // Auto-submits once the 4th digit is entered -- there's no separate submit button in the design.
  useEffect(() => {
    if (pin.length !== 4) return
    let cancelled = false
    setError('')
    setLoading(true)
    apiFetch('/auth/login', { method: 'POST', body: { user_id: userId, pin } })
      .then((session) => {
        if (cancelled) return
        rememberUser(session.user.user_id)
        onLogin(session)
      })
      .catch((err) => {
        if (cancelled) return
        setError(ERROR_MESSAGES[err.code] ?? err.detail ?? 'No se pudo iniciar sesión.')
        setPin('')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pin])

    return (
    <>
      <NavBar />
      <div className="screen-center auth-background">
        <div className="screen auth-card">
          <div className="screen-header auth-header">
            <i className="fi fi-rr-user" aria-hidden="true" />
            <h1 className="text-heading">Iniciar sesión</h1>
          </div>
          <p className="text-body-small text-muted auth-subtitle">Accede a la plataforma de ProEmpresas.</p>

          <div className="divider" />

          {idleLoggedOut && <p className="text-body-small text-negative">Tu sesión se cerró por inactividad.</p>}

          <AccountSelector
            options={options}
            value={userId}
            onChange={(id) => {
              setUserId(id)
              setPin('')
              setError('')
            }}
          />

          {userId && (
            <div className="pin-section">
              <h2 className="text-body-small text-mobile-body ">Introduce tu PIN</h2>
              {/* key={userId}: picking a different account is a button click, which blurs the PIN
                  input like any other click away from it -- remounting on the new account re-runs
                  PINInput's own auto-focus so typing can resume immediately, the focus ring (its
                  existing pin-digit-focus styling) included. */}
              <PINInput key={userId} value={pin} onChange={setPin} size='s' keepFocus/>
            </div>
          )}

          {error && <p className="field-error">{error}</p>}
          {loading && (
            <p className="text-body-small">
              <span className="spinner" aria-hidden="true" /> Entrando…
            </p>
          )}
        </div>
      </div>
    </>
  )
}