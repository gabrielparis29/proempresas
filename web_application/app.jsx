import { useState } from 'react'
import { apiFetch } from './api.js'
import LoginScreen from './modules/identity_access/LoginScreen.jsx'
import SignUpScreen from './modules/identity_access/SignUpScreen.jsx'
import CreateUserScreen from './modules/identity_access/CreateUserScreen.jsx'
import HomeScreen from './modules/process_execution/HomeScreen.jsx'
import PrimerContactoScreen from './modules/process_execution/PrimerContactoScreen.jsx'
import InformacionClienteScreen from './modules/process_execution/InformacionClienteScreen.jsx'
import InformacionPrestamoScreen from './modules/process_execution/InformacionPrestamoScreen.jsx'

export default function App() {
  const [session, setSession] = useState(null)
  const [view, setView] = useState('home')
  const [primerContactoProcessId, setPrimerContactoProcessId] = useState(null)
  const [resumedInstance, setResumedInstance] = useState(null)
  // step picks which of the built Levantamiento data-entry screens is showing for the same
  // instance/subprocessId -- switching it just swaps the rendered component; each screen fetches
  // its own data on mount, so no shared loan/client state needs to live up here.
  const [levantamiento, setLevantamiento] = useState(null)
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
        onBack={() => setView('home')}
        onSent={() => setView('home')}
      />
    )
  }

  if (primerContactoProcessId) {
    const closePrimerContacto = () => {
      setPrimerContactoProcessId(null)
      setResumedInstance(null)
    }
    return (
      <PrimerContactoScreen
        processId={primerContactoProcessId}
        instance={resumedInstance}
        token={session.access_token}
        onBack={closePrimerContacto}
        onSaved={closePrimerContacto}
      />
    )
  }

  if (levantamiento) {
    const { instance, subprocessId, step } = levantamiento
    const shared = {
      instance,
      subprocessId,
      token: session.access_token,
      onBack: () => setLevantamiento(null),
      onSelectStep: (nextStep) => setLevantamiento({ instance, subprocessId, step: nextStep }),
    }
    return step === 'prestamo' ? <InformacionPrestamoScreen {...shared} /> : <InformacionClienteScreen {...shared} />
  }

  return (
    <HomeScreen
      session={session}
      onLogout={handleLogout}
      onCreateUser={() => setView('create-user')}
      onPrimerContacto={(processId, instance) => {
        setPrimerContactoProcessId(processId)
        setResumedInstance(instance ?? null)
      }}
      onInformacionCliente={(instance, subprocessId) => setLevantamiento({ instance, subprocessId, step: 'cliente' })}
    />
  )
}