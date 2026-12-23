import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { apiFetch } from '../../api.js'
import { DOCUMENT_TYPES, NATURAL_DOCUMENT_TYPES, documentNumberError } from '../../document_number.js'
import { titleCase } from '../../text_format.js'
import { getOpenSections, setLastStep, setOpenSections } from '../../instance_nav.js'
import { findGenerarActaTarget } from '../../required_sections.js'
import TextField from '../../components/TextField.jsx'
import SelectField from '../../components/SelectField.jsx'
import DocumentNumberField from '../../components/DocumentNumberField.jsx'
import PhoneField from '../../components/PhoneField.jsx'
import DateField, { ageInYears } from '../../components/DateField.jsx'
import BooleanField from '../../components/BooleanField.jsx'
import CiiuField from '../../components/CiiuField.jsx'
import CityField from '../../components/CityField.jsx'
import AccordionSection from '../../components/AccordionSection.jsx'
import DropOverlay from '../../components/DropOverlay.jsx'
import ReferenceList from '../../components/ReferenceList.jsx'
import FotoRapida from '../../components/FotoRapida.jsx'
import Label from '../../components/Label.jsx'
import { AUTOSAVE_DELAY_MS, UPLOAD_SAVE_DELAY_MS } from '../../components/SaveStatus.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import { EMAIL_PATTERN, isFulfilled, nameFulfilled, emailFulfilled, addressFulfilled } from '../../field_fulfillment.js'

const ACTIVITY_PHOTO_FILE_TYPE = 1

// Mirrors application_backend's CLIENT_TYPE_OF_DOCUMENT -- only used here to pick a sensible
// default for the Tipo de cliente toggle from the document type Primer Contacto already set,
// before this screen's own entry (if any) has its own client_type_id saved.
const CLIENT_TYPE_OF_DOCUMENT = { 0: 1, 1: 0, 2: 0 }
const CLIENT_TYPES = [{ value: 0, label: 'Natural' }, { value: 1, label: 'Jurídico' }]

// Mirrors process_data_entries.BASIC_DATA_FIELDS -- Datos básicos' own "7/14" counts exactly
// these keys on `client`, the same ones basic_data's own completion flag already checks.
const BASIC_DATA_KEYS = [
  'client_type_id', 'client_name', 'user_document_type', 'client_document_number', 'birth_date',
  'birth_city_id', 'client_ciiu_code', 'client_email', 'client_contact_number', 'client_main_address',
  'main_address_city_id', 'client_height', 'client_weight', 'owns_real_estate',
]

// Mirrors process_data_entries.fields_filled: present and non-blank, not just truthy (so a
// boolean false, like owns_real_estate, still counts as filled).
function countFilled(values, keys) {
  return keys.filter((key) => values[key] !== undefined && values[key] !== null && values[key] !== '').length
}

// Mirrors process_data_entries.map_section_complete's own per-card rule: a reference card only
// counts once every one of its fields is filled -- an empty or half-filled card some fields some
// blank stays out of the count instead of showing as "1" just for existing.
function countCompleteEntries(entries, keys) {
  // A just-deleted card is marked null (ReferenceList.removeEntry), not dropped from the object,
  // until the save round-trip clears it out -- still worth filtering out here in the meantime.
  return Object.values(entries).filter((entry) => entry && keys.every((key) => entry[key] !== undefined && entry[key] !== null && entry[key] !== '')).length
}

// Shown inline the moment it doesn't match, instead of only surfacing as a failed autosave with a
// generic "datos inválidos" once the backend rejects it.
function emailError(value) {
  if (!value) return null
  return EMAIL_PATTERN.test(value) ? null : 'Formato de correo inválido.'
}

// Mirrors process_data_entries.check_birth_date -- Persona Natural needs a legal adult; Jurídico
// only needs a founding date that's actually in the past, not a person's own coming-of-age.
const MINIMUM_NATURAL_CLIENT_AGE = 18

function birthDateError(value, isJuridico) {
  if (!value) return null
  const age = ageInYears(value)
  if (isJuridico) return age > 0 ? null : 'La fecha de fundación debe ser anterior a hace un año.'
  return age >= MINIMUM_NATURAL_CLIENT_AGE ? null : `El cliente debe ser mayor de edad (${MINIMUM_NATURAL_CLIENT_AGE} años).`
}

const QUALITATIVE_FIELDS = [
  { key: 'main_activity', title: 'Actividad Principal.', hint: 'Desarrollo del negocio desde sus inicios. Experiencia. Antigüedad.' },
  { key: 'products_services', title: 'Productos o Servicios.', hint: 'Descripción del proceso. Productos. Servicios. Estructura de ventas.' },
  { key: 'business_organization', title: 'Organización del Negocio.', hint: 'Número de empleados. Experiencia de los administradores.' },
  { key: 'willingness_to_pay', title: 'Voluntad de Pago.', hint: 'Unidad familiar. Referencias. Antecedentes.' },
  { key: 'investment_plan', title: 'Plan de Inversión.', hint: 'Tipo de inversión. Destino y monto.' },
  { key: 'cash_flow_basis', title: 'Bases para el cálculo del flujo de caja.', hint: '' },
  { key: 'risks', title: 'Riesgos.', hint: 'Del negocio, mercado, financiero, gerencial y/o tecnológico.' },
  { key: 'weaknesses', title: 'Debilidades.', hint: 'A concepto del ejecutivo.' },
  { key: 'strengths', title: 'Fortalezas.', hint: 'A concepto del ejecutivo.' },
  { key: 'final_impressions', title: 'Impresiones finales.', hint: '' },
]

const FAMILY_FIELDS = (kinships) => [
  { key: 'reference_name', label: 'Nombre', type: 'text', placeholder: 'Nombre completo', titleCase: true, fulfilled: nameFulfilled },
  { key: 'reference_contact_number', label: 'Teléfono de contacto', type: 'phone', placeholder: '310 000 0000' },
  { key: 'reference_occupation', label: 'Ocupación', type: 'text', placeholder: 'Ocupación' },
  { key: 'kinship_id', label: 'Parentesco', type: 'select', placeholder: 'Selecciona el parentesco', options: kinships },
  { key: 'observations', label: 'Observaciones', type: 'text', placeholder: 'Observaciones', fullWidth: true },
]

const SECTOR_FIELDS = [
  { key: 'name', label: 'Nombre', type: 'text', placeholder: 'Nombre completo', titleCase: true, fulfilled: nameFulfilled },
  { key: 'reference_address', label: 'Dirección de referencia', type: 'text', placeholder: 'Dirección de referencia', fulfilled: addressFulfilled },
  { key: 'observations', label: 'Observaciones', type: 'text', placeholder: 'Observaciones', fullWidth: true },
]

const COMMERCIAL_FIELDS = (paymentMethods) => [
  { key: 'name', label: 'Nombre', type: 'text', placeholder: 'Nombre completo', titleCase: true, fulfilled: nameFulfilled },
  { key: 'reference_address', label: 'Dirección de referencia', type: 'text', placeholder: 'Dirección de referencia', fulfilled: addressFulfilled },
  { key: 'reference_contact_number', label: 'Teléfono de contacto', type: 'phone', placeholder: '310 000 0000' },
  { key: 'reference_business_relation', label: 'Relación comercial', type: 'text', placeholder: 'Relación comercial' },
  { key: 'reference_birth_date', label: 'Fecha de fundación', type: 'date' },
  { key: 'payment_method_id', label: 'Forma de pago', type: 'select', placeholder: 'Selecciona la forma de pago', options: paymentMethods },
  { key: 'reference_amount', label: 'Monto de referencia', type: 'currency', placeholder: '0' },
  { key: 'observations', label: 'Observaciones', type: 'text', placeholder: 'Observaciones', fullWidth: true },
]

// instance is the PendingItem Reanudar already has (process, client, process_instance_id) --
// or, for a process started straight from desktop, a process_instance_id of null and nothing
// recollected yet (see HomeScreen's onCreateLevantamiento). subprocessId comes from the resume()
// call HomeScreen made to get here (Levantamiento's own subprocess_id), since the PATCH route
// needs it either way.
export default function InformacionClienteScreen({
  instance, subprocessId, token, onSelectStep, redirectError, pendingHighlight,
  completionSections, onCompletionChange, onClientNameChange, generarActaRef,
  onSaveStatusChange, saveRef, onInstanceCreated,
}) {
  // A brand-new instance (desktop, no Primer contacto) is only actually created once there's
  // something worth saving -- handleSave's own create-then-save branch below -- the same pattern
  // Primer Contacto itself uses. From then on this is what every fetch/save below keys off of,
  // not the (possibly still null) instance.process_instance_id prop.
  const [instanceId, setInstanceId] = useState(instance.process_instance_id)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(redirectError || '')
  const [saving, setSaving] = useState(false)
  const savingRef = useRef(false)
  // Set when a save is requested while one is already in flight, instead of just dropping it --
  // the in-flight call's own finally below retries once more through saveRef (the latest closure,
  // not this stale one) so the edit that caused the collision doesn't sit unsaved while dirty
  // still gets cleared by the call that beat it to the network.
  const pendingRetryRef = useRef(false)
  // Sets just before the create-branch of handleSave below assigns a freshly minted instanceId --
  // the effect below reads and clears it so that one re-run skips its own refetch, instead of
  // overwriting client/qualitativeReport/etc. with the server's not-yet-fully-saved snapshot of
  // the very data this same handleSave call is about to go on and PATCH in.
  const justCreatedRef = useRef(false)
  const [dirty, setDirty] = useState(false)
  const [open, setOpen] = useState(() => getOpenSections(instanceId, 'cliente') ?? { basic_data: true })

  const [client, setClient] = useState({})
  const [qualitativeReport, setQualitativeReport] = useState({})
  const [familyReferences, setFamilyReferences] = useState({})
  const [sectorReferences, setSectorReferences] = useState({})
  const [commercialReferences, setCommercialReferences] = useState({})

  const [existingPhotos, setExistingPhotos] = useState([])
  const [newUploadIds, setNewUploadIds] = useState([])
  // Lets a screen-wide drop (DropOverlay) feed photos straight into this gallery.
  const activityPhotosRef = useRef(null)
  const [catalogs, setCatalogs] = useState({ kinships: [], paymentMethods: [] })

  // Catalogs don't belong to any one instance -- fetched either way, draft or not.
  useEffect(() => {
    let cancelled = false
    apiFetch('/catalogs', { token })
      .then(({ catalogs: allCatalogs }) => {
        if (cancelled) return
        setCatalogs({
          kinships: allCatalogs.kinships.map((item) => ({ value: item.id, label: item.description })),
          paymentMethods: allCatalogs['payment-methods'].map((item) => ({ value: item.id, label: item.description })),
        })
      })
      .catch(() => { if (!cancelled) setError('No se pudo cargar la información guardada.') })
    return () => { cancelled = true }
  }, [token])

  useEffect(() => {
    if (justCreatedRef.current) {
      justCreatedRef.current = false
      return undefined
    }
    // A draft (no instanceId yet) has nothing saved to fetch -- just Tipo de cliente/documento's
    // own default, the same one a saved entry missing both keys gets backfilled below.
    if (!instanceId) {
      const defaultClientTypeId = CLIENT_TYPE_OF_DOCUMENT[instance.client.user_document_type] ?? 0
      setClient({ client_type_id: defaultClientTypeId, user_document_type: defaultClientTypeId === 1 ? 0 : 1 })
      setLoading(false)
      return undefined
    }
    let cancelled = false
    Promise.all([
      apiFetch(`/process-instances/${instanceId}/data`, { token }),
      apiFetch(`/process-instances/${instanceId}/files?file_type_id=${ACTIVITY_PHOTO_FILE_TYPE}`, { token })
        .then(({ items }) => Promise.all(items.map((file) =>
          apiFetch(`/files/${file.file_id}/download-url`, { token }).then(({ url }) => ({ file_id: file.file_id, url })),
        ))),
    ])
      .then(([data, photos]) => {
        if (cancelled) return
        const entry = data.entries.find((item) => item.subprocess_id === subprocessId)
        const payload = entry?.payload ?? {}
        const loadedClient = payload.client ?? {}
        // Tipo de cliente / Tipo del documento show a real default (not a blank placeholder) the
        // moment this screen loads, so the Natural/Jurídico toggle always has one of its two
        // actual states -- bake that default into state right away, or an untouched dropdown
        // looks filled in already, but its key is never actually in `client`, so it never
        // autosaves until the user happens to touch that specific field.
        const defaultClientTypeId = loadedClient.client_type_id ?? CLIENT_TYPE_OF_DOCUMENT[instance.client.user_document_type] ?? 0
        const backfilledType = loadedClient.client_type_id == null || loadedClient.user_document_type == null
        // Primer contacto's own name/document (Fotos de la actividad's own personal_data-backed
        // fields) carry over here the same way its photos already do -- only filling a gap this
        // entry hasn't already got its own saved answer for, same as the type backfill above.
        const backfilledName = loadedClient.client_name == null && instance.client.client_name != null
        const backfilledDocumentNumber = loadedClient.client_document_number == null && instance.client.client_document_number != null
        setClient({
          ...loadedClient,
          client_type_id: defaultClientTypeId,
          user_document_type: loadedClient.user_document_type ?? (defaultClientTypeId === 1 ? 0 : 1),
          ...(backfilledName && { client_name: instance.client.client_name }),
          ...(backfilledDocumentNumber && { client_document_number: instance.client.client_document_number }),
        })
        // A saved instance missing any of these keys needs that backfilled default written back,
        // even if the user changes nothing else -- otherwise it never gets past this same gap.
        if (backfilledType || backfilledName || backfilledDocumentNumber) setDirty(true)
        setQualitativeReport(payload.qualitative_report ?? {})
        setFamilyReferences(payload.family_references ?? {})
        setSectorReferences(payload.sector_references ?? {})
        setCommercialReferences(payload.commercial_references ?? {})
        onCompletionChange(data.completion.sections, data.completion.percent)
        setExistingPhotos(photos)
      })
      .catch(() => { if (!cancelled) setError('No se pudo cargar la información guardada.') })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [instanceId, subprocessId, token])

  // Only one of these 6 accordions is ever open at a time -- opening one closes whichever else
  // was open, the same as every other Levantamiento screen.
  function toggleSection(key) {
    setOpen((current) => ({ [key]: !current[key] }))
  }

  // Generar Acta clicked before everything required is done: opens and briefly flashes the given
  // section (a required_sections.js key, which is always this screen's own accordion key), and
  // leaves a momentary note when that's not the only thing still missing elsewhere.
  const [highlightedSection, setHighlightedSection] = useState(null)
  function highlightSection(key, moreLeft) {
    setOpen({ [key]: true })
    setHighlightedSection(key)
    if (moreLeft) setError('Hay más secciones pendientes por completar.')
    setTimeout(() => setHighlightedSection(null), 1600)
    if (moreLeft) setTimeout(() => setError((current) => (current === 'Hay más secciones pendientes por completar.' ? '' : current)), 4000)
  }

  // pendingHighlight: another screen sent the user here, with which section to open already
  // decided -- run it once, right after mount.
  useEffect(() => {
    if (pendingHighlight) highlightSection(pendingHighlight.section, pendingHighlight.moreLeft)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  function handleGenerarActaClick() {
    const target = findGenerarActaTarget(completionSections, false)
    if (!target) {
      onSelectStep('acta', undefined, true)
    } else if (target.step === 'cliente') {
      highlightSection(target.section, target.moreLeft)
    } else {
      onSelectStep(target.step, undefined, false, { section: target.section, moreLeft: target.moreLeft })
    }
  }

  // The header's own Generar Acta button lives in LevantamientoShell, which doesn't have access to
  // this screen's own completionSections/highlightSection -- handing it the latest handler through
  // a ref (instead of lifting all of that state too) is the smaller change.
  useLayoutEffect(() => {
    generarActaRef.current = handleGenerarActaClick
  })

  // Same handoff for the autosave status row (.action-zone), also owned by LevantamientoShell now
  // -- it reads this screen's own dirty/saving/error, and retries through this screen's own save.
  useLayoutEffect(() => {
    saveRef.current = handleSave
  })
  useEffect(() => {
    onSaveStatusChange({ dirty: dirty || newUploadIds.length > 0, saving, error })
  }, [dirty, newUploadIds, saving, error, onSaveStatusChange])

  // Always-current "is there anything unsaved right now" for the visibility listener below, which
  // (unlike the debounce effect) only ever wants the LATEST answer at the moment the tab is
  // actually hidden -- a ref updated every render, instead of a dependency array, so the listener
  // itself only needs to be attached once.
  const unsavedRef = useRef(false)
  unsavedRef.current = dirty || newUploadIds.length > 0

  // Best-effort save the moment this tab stops being the visible one -- covers switching tabs/apps,
  // minimizing, and (less reliably, since the page may not get the chance to finish) closing the
  // tab or browser outright. visibilitychange fires in every one of those cases and well before an
  // actual close; pagehide is the backstop for the cases visibilitychange's "hidden" state doesn't
  // reliably precede (notably iOS Safari). Reads through saveRef (kept current just above) rather
  // than calling handleSave directly, so this doesn't need re-subscribing on every keystroke just
  // to keep its own closure fresh.
  useEffect(() => {
    function saveIfUnsaved() {
      if (unsavedRef.current) saveRef.current?.()
    }
    function handleVisibilityChange() {
      if (document.visibilityState === 'hidden') saveIfUnsaved()
    }
    document.addEventListener('visibilitychange', handleVisibilityChange)
    window.addEventListener('pagehide', saveIfUnsaved)
    return () => {
      document.removeEventListener('visibilitychange', handleVisibilityChange)
      window.removeEventListener('pagehide', saveIfUnsaved)
    }
  }, [saveRef])

  // Same reason the header's name isn't read from `instance.client` here: Datos básicos is the
  // live-edited source, so the shell's header is kept in sync with every keystroke instead of only
  // updating after a save round-trip -- skipped while still loading, or this would flash
  // "Desconocido" into the header for every other step before the real name loads.
  useEffect(() => {
    if (!loading) onClientNameChange(client.client_name || '')
  }, [loading, client.client_name, onClientNameChange])

  // Remembers this instance's last-visited step and, on it, which accordion sections were open --
  // so reopening it from Pendientes lands exactly where it was left, per instance. Nothing to key
  // this by yet for a draft -- it starts being remembered once it's actually created.
  useEffect(() => {
    if (instanceId) setLastStep(instanceId, 'cliente')
  }, [instanceId])

  useEffect(() => {
    if (instanceId) setOpenSections(instanceId, 'cliente', open)
  }, [instanceId, open])

  async function handleDeletePhoto(fileId) {
    if (!window.confirm('¿Eliminar esta foto? Esta acción no se puede deshacer.')) return
    try {
      const { completion } = await apiFetch(`/process-instances/${instanceId}/files/${fileId}`, { method: 'DELETE', token })
      setExistingPhotos((current) => current.filter((photo) => photo.file_id !== fileId))
      onCompletionChange(completion.sections, completion.percent)
    } catch {
      setError('No se pudo eliminar la foto.')
    }
  }

  function updateClient(key, value) {
    setClient((current) => ({ ...current, [key]: value }))
    setDirty(true)
  }

  function updateQualitative(key, value) {
    setQualitativeReport((current) => ({ ...current, [key]: value }))
    setDirty(true)
  }

  function handleClientTypeChange(newType) {
    updateClient('client_type_id', newType)
    updateClient('user_document_type', newType === 1 ? 0 : 1)
  }

  function withDirty(setter) {
    return (value) => {
      setter(value)
      setDirty(true)
    }
  }

  const clientTypeId = client.client_type_id ?? CLIENT_TYPE_OF_DOCUMENT[instance.client.user_document_type] ?? 0
  const isJuridico = clientTypeId === 1
  const docError = documentNumberError(client.user_document_type ?? 1, client.client_document_number ?? '')

  async function handleSave() {
    if (savingRef.current) {
      pendingRetryRef.current = true
      return
    }
    savingRef.current = true
    setError('')
    setSaving(true)
    try {
      let id = instanceId
      let pendingUploadIds = newUploadIds
      const justCreated = !id
      if (!id) {
        // The first save of a draft is what actually creates it -- whatever's filled in so far
        // (client fields, qualitative/references data, or just a staged photo) is reason enough;
        // Información del cliente, unlike Primer contacto, never requires name/document/a photo
        // specifically, so this can and often will create a client with nothing identifying yet.
        const created = await apiFetch('/process-instances', {
          method: 'POST',
          token,
          body: {
            process_id: instance.process.process_id,
            client: {
              client_name: client.client_name || '',
              user_document_type: client.user_document_type ?? 1,
              client_document_number: client.client_document_number || '',
            },
            upload_ids: newUploadIds,
          },
        })
        id = created.process_instance_id
        justCreatedRef.current = true
        setInstanceId(id)
        onInstanceCreated?.(id)
        pendingUploadIds = [] // already attached by the create call above
      }
      const response = await apiFetch(`/process-instances/${id}/data/entries/${subprocessId}`, {
        method: 'PATCH',
        token,
        body: {
          client,
          qualitative_report: qualitativeReport,
          family_references: familyReferences,
          sector_references: sectorReferences,
          commercial_references: commercialReferences,
        },
      })
      // Datos básicos is the canonical place to edit name/document once Primer Contacto is done,
      // so it has to write through to the same `clients` row Pendientes/Historial's cards read --
      // not just its own process_data_entries copy -- or they're left showing Primer Contacto's
      // (often blank) original values forever. Skipped when both are still blank: the /client
      // endpoint rejects an entirely empty client the same way Primer Contacto's own save does.
      // Also skipped right after creating it above, which already set the same two fields.
      if (!justCreated && (client.client_name || client.client_document_number)) {
        await apiFetch(`/process-instances/${id}/client`, {
          method: 'PATCH',
          token,
          body: {
            client_name: client.client_name || '',
            user_document_type: client.user_document_type,
            client_document_number: client.client_document_number || '',
          },
        })
      }
      // The PATCH's own completion is already stale for activity_photos the moment a photo is
      // attached below -- it reflects file_counts as of the PATCH, before this loop existed. Each
      // attach response carries its own up-to-date completion instead, same as this route always
      // returns; the last one attached is the one that reflects all of them.
      let completion = response.completion
      for (const uploadId of pendingUploadIds) {
        const attached = await apiFetch(`/process-instances/${id}/files`, {
          method: 'POST',
          token,
          body: { upload_id: uploadId, file_type_id: ACTIVITY_PHOTO_FILE_TYPE },
        })
        completion = attached.completion
      }
      if (newUploadIds.length > 0) {
        const { items } = await apiFetch(`/process-instances/${id}/files?file_type_id=${ACTIVITY_PHOTO_FILE_TYPE}`, { token })
        const photos = await Promise.all(items.map((file) =>
          apiFetch(`/files/${file.file_id}/download-url`, { token }).then(({ url }) => ({ file_id: file.file_id, url })),
        ))
        setExistingPhotos(photos)
        setNewUploadIds([])
      }
      onCompletionChange(completion.sections, completion.percent)
      setDirty(false)
    } catch (err) {
      if (err.code === 'data_locked') {
        setError('Ya no se puede modificar: el proceso tiene un documento o está completado.')
      } else if (err.code === 'validation_error') {
        setError(err.errors?.[0]?.message ?? 'Hay datos inválidos.')
      } else if (err.code === 'client_exists') {
        setError('Ya existe un cliente con este número de documento.')
      } else {
        setError('No se pudo guardar la información.')
      }
    } finally {
      setSaving(false)
      savingRef.current = false
      if (pendingRetryRef.current) {
        pendingRetryRef.current = false
        if (unsavedRef.current) saveRef.current?.()
      }
    }
  }

  // Autosaves a short pause after the last change instead of waiting for a Guardar click --
  // depending on the fields themselves (not just `dirty`) so a burst of edits keeps resetting the
  // timer with each one's own latest values, rather than firing once on stale data. A freshly
  // staged photo counts as its own reason to save even though FotoRapida's onChange doesn't mark
  // `dirty` -- it also fires once on mount with an empty list, which would otherwise autosave
  // nothing the moment the screen opens. This only schedules the attempt -- handleSave's own
  // savingRef guard is what actually keeps two overlapping saves from racing each other; gating
  // the schedule itself on `saving` would instead retry a failed save forever; with nothing about
  // the data having changed, it would just fail the same way every time.
  useEffect(() => {
    if (!dirty && newUploadIds.length === 0) return
    const timeout = setTimeout(() => { handleSave() }, AUTOSAVE_DELAY_MS)
    return () => clearTimeout(timeout)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [client, qualitativeReport, familyReferences, sectorReferences, commercialReferences, newUploadIds, dirty])

  // A finished upload is its own "I'm done with this" moment, same as leaving a field -- saves
  // on UPLOAD_SAVE_DELAY_MS instead of making it wait out the rest of AUTOSAVE_DELAY_MS alongside
  // typed fields. Skips the mount-time run (FotoRapida's onChange firing once with an empty list,
  // same reason the debounce effect above excludes that moment too).
  const uploadsMountedRef = useRef(false)
  useEffect(() => {
    if (!uploadsMountedRef.current) {
      uploadsMountedRef.current = true
      return
    }
    if (newUploadIds.length === 0) return
    const timeout = setTimeout(() => { handleSave() }, UPLOAD_SAVE_DELAY_MS)
    return () => clearTimeout(timeout)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [newUploadIds])

  // Leaving a field is as clear a "done with this edit" signal as leaving the screen entirely --
  // saves right away instead of waiting out AUTOSAVE_DELAY_MS. React's onBlur bubbles (it's
  // synthesized from focusout, unlike the native non-bubbling blur event), so this one handler on
  // the form's own root catches it leaving any field inside.
  function handleBlur() {
    if (dirty) handleSave()
  }

  if (loading) {
    return (
      <div className="subtabs-container">
        <Skeleton className="skeleton-line" style={{ width: '40%', height: 32 }} />
        <div className="skeleton-row">
          <Skeleton style={{ height: 40, maxWidth: 420 }} />
          <Skeleton className="skeleton-card" />
          <Skeleton className="skeleton-card" />
          <Skeleton className="skeleton-card" />
        </div>
      </div>
    )
  }

  // What a file dropped anywhere on the screen should land on, if anything -- Fotos de la
  // actividad is the only one of these 6 accordions with a field to catch it.
  const dropTargets = open.activity_photos
    ? [{
        key: 'activity_photos',
        label: 'Fotos de la actividad',
        onDrop: (files) => activityPhotosRef.current?.acceptFiles(files),
      }]
    : []

  return (
    <>
      <DropOverlay targets={dropTargets} />
      <div className="subtabs-container" onBlur={handleBlur}>
        <AccordionSection
          title="Datos básicos"
          complete={!!completionSections.basic_data}
          progress={[countFilled(client, BASIC_DATA_KEYS), BASIC_DATA_KEYS.length]}
          open={!!open.basic_data}
          onToggle={() => toggleSection('basic_data')}
          highlighted={highlightedSection === 'basic_data'}
        >
          <div className="field-section-divider" />
          <div className="field-grid">
            <SelectField
              label="Tipo de cliente"
              value={clientTypeId}
              onChange={(event) => handleClientTypeChange(Number(event.target.value))}
              options={CLIENT_TYPES}
            />
            <TextField
              label="Nombre"
              placeholder="Nombre completo"
              value={client.client_name ?? ''}
              onChange={(event) => updateClient('client_name', titleCase(event.target.value))}
              fulfilled={nameFulfilled(client.client_name)}
            />
            {isJuridico ? (
              <DocumentNumberField
                label="NIT"
                placeholder="Número de NIT"
                documentType={0}
                value={client.client_document_number ?? ''}
                onChange={(value) => updateClient('client_document_number', value)}
                error={docError}
              />
            ) : (
              <>
                <SelectField
                  label="Tipo del documento"
                  placeholder="Selecciona el tipo de documento"
                  value={client.user_document_type ?? 1}
                  onChange={(event) => updateClient('user_document_type', Number(event.target.value))}
                  options={NATURAL_DOCUMENT_TYPES}
                />
                <DocumentNumberField
                  label="Número del Documento"
                  placeholder="Número de documento"
                  documentType={client.user_document_type ?? 1}
                  value={client.client_document_number ?? ''}
                  onChange={(value) => updateClient('client_document_number', value)}
                  error={docError}
                />
              </>
            )}
            <DateField
              label={isJuridico ? 'Fecha de fundación' : 'Fecha de nacimiento'}
              showAge
              value={client.birth_date ?? ''}
              onChange={(event) => updateClient('birth_date', event.target.value)}
              error={birthDateError(client.birth_date, isJuridico)}
            />
            <CityField
              label={isJuridico ? 'Ciudad de fundación' : 'Ciudad de nacimiento'}
              value={client.birth_city_id ?? null}
              onChange={(id) => updateClient('birth_city_id', id)}
              token={token}
            />
            <div className="field-grid-full">
              <CiiuField
                label="Código CIIU"
                value={client.client_ciiu_code ?? ''}
                onChange={(code) => updateClient('client_ciiu_code', code)}
                token={token}
              />
            </div>
          </div>

          <div className="field-section-divider" />
          <div className="field-grid">
            <TextField
              label="Correo electrónico"
              type="email"
              placeholder="correo@ejemplo.com"
              value={client.client_email ?? ''}
              onChange={(event) => updateClient('client_email', event.target.value.replace(/\s+/g, '').toLowerCase())}
              error={emailError(client.client_email)}
              fulfilled={emailFulfilled(client.client_email)}
            />
            <PhoneField
              label="Número de Celular"
              placeholder="310 000 0000"
              value={client.client_contact_number ?? ''}
              onChange={(value) => updateClient('client_contact_number', value)}
            />
            <TextField
              label="Dirección principal"
              placeholder="Dirección principal"
              value={client.client_main_address ?? ''}
              onChange={(event) => updateClient('client_main_address', event.target.value)}
              fulfilled={addressFulfilled(client.client_main_address)}
            />
            <CityField
              label="Ciudad de residencia"
              value={client.main_address_city_id ?? null}
              onChange={(id) => updateClient('main_address_city_id', id)}
              token={token}
            />
          </div>

          <div className="field-section-divider" />
          <div className="field-grid">
            <TextField
              label={isJuridico ? 'Estatura R. Legal (cm)' : 'Estatura (cm)'}
              type="number"
              placeholder="0"
              value={client.client_height ?? ''}
              onChange={(event) => updateClient('client_height', event.target.value === '' ? null : Number(event.target.value))}
            />
            <TextField
              label={isJuridico ? 'Peso R. Legal (kg)' : 'Peso (kg)'}
              type="number"
              placeholder="0"
              value={client.client_weight ?? ''}
              onChange={(event) => updateClient('client_weight', event.target.value === '' ? null : Number(event.target.value))}
            />
            <TextField
              label={isJuridico ? 'IMC R. Legal' : 'IMC'}
              mandatory={false}
              value={client.client_height && client.client_weight ? (client.client_weight / (client.client_height / 100) ** 2).toFixed(1) : ''}
              disabled
              readOnly
              onChange={() => {}}
            />
          </div>

          <div className="field-section-divider" />

          <div className="field-grid">
            <div className="field-grid-full">
              <BooleanField
                label="¿Posee propiedad raíz?"
                value={client.owns_real_estate ?? null}
                onChange={(value) => updateClient('owns_real_estate', value)}
              />
            </div>
          </div>
        </AccordionSection>

        <AccordionSection
          title="Informe cualitativo"
          complete={!!completionSections.qualitative_report}
          progress={[countFilled(qualitativeReport, QUALITATIVE_FIELDS.map((field) => field.key)), QUALITATIVE_FIELDS.length]}
          open={!!open.qualitative_report}
          onToggle={() => toggleSection('qualitative_report')}
          highlighted={highlightedSection === 'qualitative_report'}
        >
          {QUALITATIVE_FIELDS.map((field, index) => {
            const done = isFulfilled(qualitativeReport[field.key])
            return (
              <div className="field" key={field.key}>
                <Label mandatory={!done}>
                  {index + 1}. {field.title} {field.hint && <span className="text-muted">{field.hint}</span>}
                </Label>
                <textarea
                  // shortcut: scrollHeight reflects the typed value, not the placeholder, so an
                  // empty field won't grow to fit a placeholder that wraps to 2+ lines -- fine
                  // while it's this short, revisit with a mirrored measuring element if it grows.
                  ref={(el) => {
                    if (!el) return
                    el.style.height = 'auto'
                    el.style.height = `${el.scrollHeight}px`
                  }}
                  className={`field-input field-input-textarea${!done ? ' field-input-pending' : ''}`}
                  rows={1}
                  placeholder="Escribe tu respuesta"
                  value={qualitativeReport[field.key] ?? ''}
                  onChange={(event) => updateQualitative(field.key, event.target.value)}
                />
              </div>
            )
          })}
        </AccordionSection>

        <AccordionSection
          title="Fotos de la actividad"
          complete={!!completionSections.activity_photos}
          count={existingPhotos.length + newUploadIds.length}
          open={!!open.activity_photos}
          onToggle={() => toggleSection('activity_photos')}
          highlighted={highlightedSection === 'activity_photos'}
        >
          <FotoRapida
            ref={activityPhotosRef}
            key={existingPhotos.length}
            token={token}
            mandatory
            onChange={setNewUploadIds}
            existingPhotos={existingPhotos}
            onDeleteExisting={handleDeletePhoto}
          />
        </AccordionSection>

        <AccordionSection
          title="Referencias familiares"
          mandatory={false}
          complete={completionSections.family_references || undefined}
          count={countCompleteEntries(familyReferences, FAMILY_FIELDS(catalogs.kinships).map((field) => field.key))}
          open={!!open.family_references}
          onToggle={() => toggleSection('family_references')}
        >
          <ReferenceList entries={familyReferences} onChange={withDirty(setFamilyReferences)} fields={FAMILY_FIELDS(catalogs.kinships)} />
        </AccordionSection>

        <AccordionSection
          title="Referencias del sector"
          mandatory={false}
          complete={completionSections.sector_references || undefined}
          count={countCompleteEntries(sectorReferences, SECTOR_FIELDS.map((field) => field.key))}
          open={!!open.sector_references}
          onToggle={() => toggleSection('sector_references')}
        >
          <ReferenceList entries={sectorReferences} onChange={withDirty(setSectorReferences)} fields={SECTOR_FIELDS} />
        </AccordionSection>

        <AccordionSection
          title="Referencias comerciales"
          mandatory={false}
          complete={completionSections.commercial_references || undefined}
          count={countCompleteEntries(commercialReferences, COMMERCIAL_FIELDS(catalogs.paymentMethods).map((field) => field.key))}
          open={!!open.commercial_references}
          onToggle={() => toggleSection('commercial_references')}
        >
          <ReferenceList
            entries={commercialReferences}
            onChange={withDirty(setCommercialReferences)}
            fields={COMMERCIAL_FIELDS(catalogs.paymentMethods)}
          />
        </AccordionSection>
      </div>
    </>
  )
}