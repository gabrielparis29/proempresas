import { useEffect, useState } from 'react'
import { apiFetch } from '../../api.js'
import NavBar from '../../components/NavBar.jsx'
import PINInput from '../../components/PINInput.jsx'

export default function SignUpScreen({ token, onActivated }) {
  const [name, setName] = useState('')
  const [tier, setTier] = useState(null)
  const [loadError, setLoadError] = useState('')

  const [pin, setPin] = useState('')
  const [confirmPin, setConfirmPin] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    apiFetch('/activation/validate', { method: 'POST', body: { token } })
      .then((data) => {
        setName(data.name)
        setTier(data.tier)
      })
      .catch(() => setLoadError('Este enlace no es válido o ya expiró.'))
  }, [token])

  // Confirma tu PIN only has to match Genera tu PIN on this side -- the backend only ever
  // receives one PIN value.
  useEffect(() => {
    if (confirmPin.length !== 4) return
    if (confirmPin !== pin) {
      setError('Los PIN no coinciden.')
      setConfirmPin('')
      return
    }
    let cancelled = false
    setError('')
    setSubmitting(true)
    apiFetch('/activation/complete', { method: 'POST', body: { token, pin } })
      .then(() => {
        if (!cancelled) onActivated()
      })
      .catch((err) => {
        if (cancelled) return
        setError(err.detail ?? 'No se pudo activar la cuenta.')
      })
      .finally(() => {
        if (!cancelled) setSubmitting(false)
      })
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [confirmPin])

      if (loadError) {
    return (
      <>
        <NavBar />
        <div className="screen-center auth-background">
          <div className="screen auth-card">
            <p className="field-error">{loadError}</p>
          </div>
        </div>
      </>
    )
  }

  if (!tier) return null

  const firstName = name.split(' ')[0]

  return (
    <>
      <NavBar />
      <div className="screen-center auth-background">
        <div className="screen screen-keyboard-safe auth-card">
          <div className="screen-header auth-header">
            <i className="fi fi-rr-user-add" aria-hidden="true" />
            <h1 className="text-heading">Crear cuenta</h1>
          </div>
          <p className="text-body-small text-muted auth-subtitle">Activa tu cuenta de ProEmpresas.</p>

          <div className="divider" />

          <div className="account-data">
            <span className="text-subheading">Hola {firstName}!</span>
            <span className="text-body-small text-muted">{tier.description}</span>
          </div>

          <div className="divider" />  

          <div className="pin-section">
            <h2 className="text-body-small">Genera tu PIN</h2>
            <PINInput value={pin} onChange={setPin} />
          </div>

          <div className="pin-section">
            <h2 className="text-body-small">Confirma tu PIN</h2>
            <PINInput value={confirmPin} onChange={setConfirmPin} autoFocus={pin.length === 4} />
          </div>

          {error && <p className="field-error">{error}</p>}
          {submitting && <p className="text-body-small">Activando…</p>}
        </div>
      </div>
    </>
  )
}