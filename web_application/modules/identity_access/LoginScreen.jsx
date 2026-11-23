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

export default function LoginScreen({ onLogin }) {
  const [options, setOptions] = useState([])
  const [userId, setUserId] = useState('')
  const [pin, setPin] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    apiFetch('/auth/sign-in-options')
      .then((page) => {
        setOptions(page.items)
        if (page.items[0]) setUserId(page.items[0].user_id)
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
        if (!cancelled) onLogin(session)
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
      <div className="screen-center">
        <div className="screen">
          <div className="screen-header">
            <i className="fi fi-rr-user" aria-hidden="true" />
            <h1 className="text-heading">Iniciar sesión</h1>
          </div>

          <div className="divider" />

          <AccountSelector
            options={options}
            value={userId}
            onChange={(id) => {
              setUserId(id)
              setPin('')
              setError('')
            }}
          />

          <div className="pin-section">
            <h2 className="text-body-small text-mobile-body ">Introduce tu PIN</h2>
            <PINInput value={pin} onChange={setPin} size='s'/>
          </div>

          {error && <p className="field-error">{error}</p>}
          {loading && <p className="text-body-small">Entrando…</p>}
        </div>
      </div>
    </>
  )
}