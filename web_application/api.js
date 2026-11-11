const BASE = "/api/v1"

// Below 768px counts as phone, matching the X-Client_Viewport rules the backend enforces.
export function getViewport() {
    return window.innerWidth < 768 ? 'phone' : 'desktop'
}

export async function apiFetch(path, {method = 'GET', body, token} = {}) {
    const headers = { 'X-Client_Viewport': getViewport() }
    if (body !== undefined) headers['Content-Type'] = 'application/json'
    if (token) headers['Authorization'] = `Bearer ${token}`

    const response = await fetch(BASE + path, {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
    })
    const data = response.status === 204 ? null : await response.json()
    if (!response.ok) throw data
    return data
}