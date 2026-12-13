import { useEffect, useState } from 'react'
import { apiFetch, restoreSession, setSessionHandlers } from './api.js'
import { getLastStep } from './instance_nav.js'
import NavBar from './components/NavBar.jsx'
import LoginScreen from './modules/identity_access/LoginScreen.jsx'
import SignUpScreen from './modules/identity_access/SignUpScreen.jsx'
import CreateUserScreen from './modules/identity_access/CreateUserScreen.jsx'
import HomeScreen from './modules/process_execution/HomeScreen.jsx'
import PrimerContactoScreen from './modules/process_execution/PrimerContactoScreen.jsx'
import LevantamientoShell from './modules/process_execution/LevantamientoShell.jsx'
import ActaScreen from './modules/process_execution/ActaScreen.jsx'

// Where in the app this tab was -- saved on every change below and restored after a reload, as
// long as the refresh-token cookie (httpOnly, 7 days) still proves it's the same signed-in
// session. Wiped on logout or on a refresh that actually fails, so it never leaks into a
// different account logging in on the same tab.
const NAV_KEY = 'proempresas.nav'

function saveNav(nav) {
  try {
    sessionStorage.setItem(NAV_KEY, JSON.stringify(nav))
  } catch {
    // Private browsing or blocked storage -- a reload just won't restore the exact screen.
  }
}

function loadNav() {
  try {
    return JSON.parse(sessionStorage.getItem(NAV_KEY) ?? 'null')
  } catch {
    return null
  }
}

// How long with no mouse/keyboard/touch activity before the session is treated as abandoned --
// independent of, and far tighter than, the refresh-token cookie's own 7-day lifetime (that's
// just how long an actively-used session may keep renewing itself, not an inactivity policy).
// localStorage, not sessionStorage: it has to survive closing and reopening the tab (otherwise
// a "new" tab would always look like zero elapsed idle time), and it has to be shared across
// every tab of this browser (activity in one tab must count for all of them, or an idle
// background tab would end the session for an active foreground one -- they share one
// refresh-token family, so logging one out logs out every tab).
const IDLE_TIMEOUT_MS = 7 * 60 * 1000
const ACTIVITY_KEY = 'proempresas.lastActivity'
const ACTIVITY_EVENTS = ['mousedown', 'keydown', 'touchstart', 'scroll']

function markActivity() {
  try {
    localStorage.setItem(ACTIVITY_KEY, String(Date.now()))
  } catch {
    // Private browsing or blocked storage -- the idle timeout just won't survive a reload.
  }
}

function getLastActivity() {
  try {
    const value = Number(localStorage.getItem(ACTIVITY_KEY))
    return value || null
  } catch {
    return null
  }
}

function clearActivity() {
  try {
    localStorage.removeItem(ACTIVITY_KEY)
  } catch {
    // Nothing to clean up if storage was never reachable in the first place.
  }
}

export default function App() {
  const [session, setSession] = useState(null)
  // True only until the mount-time silent restore below settles -- keeps a still-valid session
  // from flashing the login screen for a frame before landing back where it was.
  const [checkingSession, setCheckingSession] = useState(true)
  // Shown once on the login screen right after an idle-triggered logout, so it doesn't look like
  // the session just vanished for no reason.
  const [idleLoggedOut, setIdleLoggedOut] = useState(false)
  const [view, setView] = useState('home')
  const [primerContactoProcessId, setPrimerContactoProcessId] = useState(null)
  const [resumedInstance, setResumedInstance] = useState(null)
  // step picks which of the built Levantamiento data-entry screens is showing for the same
  // instance/subprocessId -- switching it just swaps the rendered component; each screen fetches
  // its own data on mount, so no shared loan/client state needs to live up here.
  const [levantamiento, setLevantamiento] = useState(null)
  // A finalized Acta opened from Historial -- its own instance-shaped object (no subprocessId,
  // no step-switching), separate from levantamiento's live data-entry flow.
  const [historicalActa, setHistoricalActa] = useState(null)
  // The activation email links to "/activate#token=...", read once per hash -- cleared after use.
  const [activationToken, setActivationToken] = useState(
    () => new URLSearchParams(window.location.hash.slice(1)).get('token'),
  )

  function resetNavigation() {
    setView('home')
    setPrimerContactoProcessId(null)
    setResumedInstance(null)
    setLevantamiento(null)
    setHistoricalActa(null)
  }

  // Lets api.js keep this session current across a renewal -- the one below on mount, and any
  // mid-session one triggered by a call that 401'd on an expired access token -- and send the
  // user back to login the one time a renewal is actually impossible (the refresh cookie is gone
  // or revoked), clearing the remembered screen so it can't leak into a different account.
  useEffect(() => {
    setSessionHandlers({
      onRenewed: (renewed) => {
        markActivity()
        setSession(renewed)
      },
      onExpired: () => {
        clearActivity()
        sessionStorage.clear()
        setSession(null)
      },
    })
  }, [])

  async function endSession(token, { idle = false } = {}) {
    try {
      await apiFetch('/auth/logout', { method: 'POST', token })
    } catch {
      // The session ends locally either way; a failed logout call shouldn't trap the user.
    }
    clearActivity()
    sessionStorage.clear()
    setSession(null)
    setIdleLoggedOut(idle)
    resetNavigation()
  }

  // A reload clears every bit of in-memory state, but the refresh-token cookie (httpOnly, secure,
  // 7 days) survives it -- so unless that cookie is itself expired or revoked, this restores the
  // same session and, with it, exactly the screen the user was on. But that cookie only tracks
  // whether the session was ever renewed, not whether anyone was actually at the keyboard --
  // elapsed idle time (tracked separately, see IDLE_TIMEOUT_MS above) is what decides that, and
  // it wins even when the cookie itself is still perfectly live.
  useEffect(() => {
    const lastActivity = getLastActivity()
    const idle = lastActivity != null && Date.now() - lastActivity > IDLE_TIMEOUT_MS
    restoreSession()
      .then(async (restored) => {
        if (idle) {
          await endSession(restored.access_token, { idle: true })
          return
        }
        setSession(restored)
        markActivity()
        const nav = loadNav()
        if (nav) {
          setView(nav.view)
          setPrimerContactoProcessId(nav.primerContactoProcessId)
          setResumedInstance(nav.resumedInstance)
          setLevantamiento(nav.levantamiento)
          setHistoricalActa(nav.historicalActa)
        }
      })
      .catch(() => {
        // No live refresh cookie -- the login screen below is the correct outcome.
      })
      .finally(() => setCheckingSession(false))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Keeps the remembered screen in sync with the real one, so a reload a moment later lands back
  // on it. Session-scoped (not localStorage) and wiped on logout, so it never outlives this login.
  useEffect(() => {
    if (!session) return
    saveNav({ view, primerContactoProcessId, resumedInstance, levantamiento, historicalActa })
  }, [session, view, primerContactoProcessId, resumedInstance, levantamiento, historicalActa])

  // The actual inactivity timeout: any real interaction resets the clock (shared across every
  // tab via localStorage, so an idle background tab never ends an active foreground one's
  // session), and a periodic check ends the session the first time it's found stale -- whether
  // that's because this tab sat open and untouched, or because it was closed and only reopened
  // well after IDLE_TIMEOUT_MS had already passed.
  useEffect(() => {
    if (!session) return
    function onActivity() {
      markActivity()
    }
    ACTIVITY_EVENTS.forEach((type) => document.addEventListener(type, onActivity, { passive: true }))
    const interval = setInterval(() => {
      const lastActivity = getLastActivity()
      if (lastActivity != null && Date.now() - lastActivity > IDLE_TIMEOUT_MS) {
        endSession(session.access_token, { idle: true })
      }
    }, 15000)
    return () => {
      ACTIVITY_EVENTS.forEach((type) => document.removeEventListener(type, onActivity))
      clearInterval(interval)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [session])

  function handleLogout() {
    return endSession(session.access_token)
  }

  if (checkingSession) {
    return (
      <>
        <NavBar />
        <div className="screen-center">
          <span className="spinner" aria-hidden="true" />
          <p className="text-body-small">Cargando…</p>
        </div>
      </>
    )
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
    return (
      <LoginScreen
        onLogin={(restored) => { markActivity(); setIdleLoggedOut(false); setSession(restored) }}
        idleLoggedOut={idleLoggedOut}
      />
    )
  }

  if (view === 'create-user') {
    return (
      <CreateUserScreen
        token={session.access_token}
        onBack={() => setView('home')}
        onSent={() => setView('home')}
        onHome={resetNavigation}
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
        onHome={resetNavigation}
      />
    )
  }

  if (historicalActa) {
    return (
      <ActaScreen
        instance={historicalActa}
        token={session.access_token}
        onBack={() => setHistoricalActa(null)}
        onHome={resetNavigation}
        historical
      />
    )
  }

  if (levantamiento) {
    const { instance, subprocessId, step, redirectError, autoGenerate, pendingHighlight } = levantamiento
    const shared = {
      instance,
      subprocessId,
      token: session.access_token,
      onBack: () => setLevantamiento(null),
      onHome: resetNavigation,
      // redirectError: a screen can send the user to a different step and have the message
      // waiting there already -- e.g. a duplicate document number only Información del cliente
      // can fix, caught while generating or approving the Acta on a later step. autoGenerate:
      // the header's own Generar Acta button sends it true, so arriving at the Acta step goes
      // straight into generating instead of landing on a second Generar Acta to press.
      // pendingHighlight: Generar Acta clicked early sends the user to the most leftward step
      // still missing something, with which section to open and flash waiting there already --
      // left undefined (clearing it) by every ordinary StepCounter tab switch, which only ever
      // passes the step itself.
      onSelectStep: (nextStep, nextRedirectError, nextAutoGenerate, nextPendingHighlight) =>
        setLevantamiento({
          instance, subprocessId, step: nextStep, redirectError: nextRedirectError,
          autoGenerate: nextAutoGenerate, pendingHighlight: nextPendingHighlight,
        }),
      // A process started straight from desktop has no real instance yet -- this is how
      // InformacionClienteScreen's own lazy create (its first autosave) reports the real one back
      // up once it exists, so every other step/StepCounter stops treating it as a draft.
      onInstanceCreated: (newInstanceId) =>
        setLevantamiento((current) => ({
          ...current,
          instance: { ...current.instance, process_instance_id: newInstanceId },
        })),
    }
    if (step === 'acta') return <ActaScreen {...shared} autoGenerate={autoGenerate} />
    return <LevantamientoShell {...shared} step={step} redirectError={redirectError} pendingHighlight={pendingHighlight} />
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
      onInformacionCliente={(instance, subprocessId) =>
        setLevantamiento({ instance, subprocessId, step: getLastStep(instance.process_instance_id) ?? 'cliente' })
      }
      // Desktop skips Primer contacto entirely for a process whose first step is phone/desktop
      // split (Crear only offers this for Levantamiento) -- straight into Información del
      // cliente, same shape InformacionClienteScreen always expects, just with no instance yet.
      onCreateLevantamiento={(processId, processName, subprocessId) =>
        setLevantamiento({
          instance: {
            process_instance_id: null,
            process: { process_id: processId, name: processName },
            client: { client_name: '', user_document_type: 1, client_document_number: '' },
          },
          subprocessId,
          step: 'cliente',
        })
      }
      onViewActa={setHistoricalActa}
    />
  )
}