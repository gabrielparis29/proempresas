import { useState } from 'react'
import { apiFetch } from './api.js'
import LoginScreen from './modules/identity_access/LoginScreen.jsx'
import SignUpScreen from './modules/identity_access/SignUpScreen.jsx'
import CreateUserScreen from './modules/identity_access/CreateUserScreen.jsx'
import HomeScreen from './modules/process_execution/HomeScreen.jsx'
import PrimerContactoScreen from './modules/process_execution/PrimerContactoScreen.jsx'

export default function App() {
  const [session, setSession] = useState(null)
  const [view, setView] = useState('home')
  const [primerContactoProcessId, setPrimerContactoProcessId] = useState(null)
  // The activation email links to "/activate#token=...", read once per hash -- cleared after use.
  const [activationToken, setActivationToken] = useState(
    () => new URLSearchParams(window.location.hash.slice(1)).get('token'),
  )

  async function handleLogout() {
    try {
      await apiFetch('/auth/logout', { method: 'POST', token: session.access_token })
    } catch {
      // The session ends locally either way; a failed logout call shouldn't trap the user.
    }
    setSession(null)
    setView('home')
  }

  if (!session) {
    if (activationToken) {
      return (
        <SignUpScreen
          token={activationToken}
          onActivated={() => {
            window.location.hash = ''
            setActivationToken(null)
          }}
        />
      )
    }
    return <LoginScreen onLogin={setSession} />
  }

  if (view === 'create-user') {
    return (
      <CreateUserScreen
        token={session.access_token}
        onSent={() => setView('home')}
      />
    )
  }

  if (primerContactoProcessId) {
    return (
      <PrimerContactoScreen
        processId={primerContactoProcessId}
        token={session.access_token}
        onSaved={() => setPrimerContactoProcessId(null)}
      />
    )
  }

  return (
    <HomeScreen
      session={session}
      onLogout={handleLogout}
      onCreateUser={() => setView('create-user')}
      onPrimerContacto={setPrimerContactoProcessId}
    />
  )
}