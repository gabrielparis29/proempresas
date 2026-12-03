// Remembers, per process instance, which Levantamiento step (Información del Cliente/Préstamo/
// Financiera) and which accordion sections were open on each -- so reopening an instance from
// Pendientes lands exactly where it was left, independently for however many instances are in
// progress at once. Keyed by process_instance_id in one object in localStorage (survives a reload
// or closing the tab, same as how far along the instance itself already is), so it scales to any
// number of instances without a new storage key per instance.
const KEY = 'proempresas.instanceNav'

function readAll() {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? '{}')
  } catch {
    return {}
  }
}

function writeAll(all) {
  try {
    localStorage.setItem(KEY, JSON.stringify(all))
  } catch {
    // Private browsing or blocked storage -- navigation just won't be remembered.
  }
}

export function getLastStep(instanceId) {
  return readAll()[instanceId]?.step ?? null
}

export function setLastStep(instanceId, step) {
  const all = readAll()
  all[instanceId] = { ...all[instanceId], step }
  writeAll(all)
}

export function getOpenSections(instanceId, step) {
  return readAll()[instanceId]?.open?.[step] ?? null
}

export function setOpenSections(instanceId, step, open) {
  const all = readAll()
  const current = all[instanceId] ?? {}
  all[instanceId] = { ...current, open: { ...current.open, [step]: open } }
  writeAll(all)
}

export function clearInstanceNav(instanceId) {
  const all = readAll()
  delete all[instanceId]
  writeAll(all)
}
