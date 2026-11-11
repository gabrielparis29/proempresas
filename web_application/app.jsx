import { useState } from 'react'
import { apiFetch } from './api.js'
import LoginScreen from './modules/identity_access/LoginScreen.jsx'

export default function App() {
  const [session, setSession] = useState(null)

  async function handleLogout() {
    try {
      await apiFetch('/auth/logout', { method: 'POST', token: session.access_token })
    } catch {
      // The session ends locally either way; a failed logout call shouldn't trap the user.
    }
    setSession(null)
  }

  if (!session) return <LoginScreen onLogin={setSession} />

  return (
    <div className="home-screen">
      <h1>ProEmpresas</h1>
      <p>
        Sesión iniciada como <strong>{session.user.name}</strong> ({session.user.tier.description}).
      </p>
      <button onClick={handleLogout}>Cerrar sesión</button>
    </div>
  )
}