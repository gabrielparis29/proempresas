// Relative in local dev (Vite proxies it, same origin). On GitHub Pages the API is a different
// origin entirely, so the build needs VITE_API_BASE_URL baked in (see deploy-pages.yml).
const BASE = import.meta.env.VITE_API_BASE_URL ?? "/api/v1"

// Below 768px counts as phone, matching the X-Client-Viewport rules the backend enforces.
export function getViewport() {
    return window.innerWidth < 768 ? 'phone' : 'desktop'
}

// App.jsx wires these up once, so a token renewal (on mount, or mid-session below) keeps
// session.access_token fresh for every screen, and a renewal that turns out to be impossible
// (the refresh cookie itself is gone) sends the user back to the login screen.
let onRenewed = null
let onExpired = null

export function setSessionHandlers(handlers) {
    onRenewed = handlers.onRenewed
    onExpired = handlers.onExpired
}

async function rawFetch(path, {method = 'GET', body, token, headers: extraHeaders} = {}) {
    const headers = { 'X-Client-Viewport': getViewport(), ...extraHeaders }
    if (body !== undefined) headers['Content-Type'] = 'application/json'
    if (token) headers['Authorization'] = `Bearer ${token}`

    const response = await fetch(BASE + path, {
        method,
        headers,
        credentials: 'include',
        body: body === undefined ? undefined : JSON.stringify(body),
    })
    const data = response.status === 204 ? null : await response.json()
    if (!response.ok) throw data
    return data
}

let refreshInFlight = null

// Trades the httpOnly refresh-token cookie for a new access token. The backend rotates that
// cookie on every use and treats a repeated old value as theft (revoking the whole session), so
// every caller in this tab that needs a refresh at the same moment must share one in-flight
// request instead of each firing their own.
export function restoreSession() {
    if (!refreshInFlight) {
        refreshInFlight = rawFetch('/auth/refresh', { method: 'POST' }).finally(() => { refreshInFlight = null })
    }
    return refreshInFlight
}

export async function apiFetch(path, options = {}) {
    try {
        return await rawFetch(path, options)
    } catch (err) {
        // Only an expired/invalid access token on an authenticated call is worth a silent retry.
        if (err?.code !== 'unauthenticated' || !options.token) throw err
        let session
        try {
            session = await restoreSession()
        } catch {
            onExpired?.()
            throw err
        }
        onRenewed?.(session)
        return rawFetch(path, { ...options, token: session.access_token })
    }
}