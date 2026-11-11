import { useEffect, useState } from 'react'
import { apiFetch } from '../../api.js'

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

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setLoading(true)
    try {
      const session = await apiFetch('/auth/login', { method: 'POST', body: { user_id: userId, pin } })
      onLogin(session)
    } catch (err) {
      setError(ERROR_MESSAGES[err.code] ?? err.detail ?? 'No se pudo iniciar sesión.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="login-screen">
      <h1>Iniciar sesión</h1>
      <label>
        Usuario
        <select value={userId} onChange={(event) => setUserId(event.target.value)}>
          {options.map((option) => (
            <option key={option.user_id} value={option.user_id}>
              {option.name} — {option.tier.description}
            </option>
          ))}
        </select>
      </label>
      <label>
        PIN
        <input
          type="password"
          inputMode="numeric"
          maxLength={4}
          value={pin}
          onChange={(event) => setPin(event.target.value.replace(/\D/g, ''))}
        />
      </label>
      {error && <p className="error">{error}</p>}
      <button type="submit" disabled={loading || pin.length !== 4}>
        {loading ? 'Entrando…' : 'Entrar'}
      </button>
    </form>
  )
}