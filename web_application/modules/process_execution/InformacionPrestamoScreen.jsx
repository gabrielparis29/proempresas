import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { apiFetch } from '../../api.js'
import { NATURAL_DOCUMENT_TYPES } from '../../document_number.js'
import { getOpenSections, setLastStep, setOpenSections } from '../../instance_nav.js'
import { findGenerarActaTarget } from '../../required_sections.js'
import TextField from '../../components/TextField.jsx'
import SelectField from '../../components/SelectField.jsx'
import CurrencyField from '../../components/CurrencyField.jsx'
import PercentageField from '../../components/PercentageField.jsx'
import CiiuField from '../../components/CiiuField.jsx'
import LicensePlateField from '../../components/LicensePlateField.jsx'
import MatriculaInmobiliariaField from '../../components/MatriculaInmobiliariaField.jsx'
import SingleFileField from '../../components/SingleFileField.jsx'
import DropOverlay, { isPdf, isImage } from '../../components/DropOverlay.jsx'
import AccordionSection from '../../components/AccordionSection.jsx'
import ReferenceList, { SELF_GUARANTEE_KINSHIP_ID, PERSONAL_GUARANTEE_TYPE_ID } from '../../components/ReferenceList.jsx'
import FotoRapida from '../../components/FotoRapida.jsx'
import { AUTOSAVE_DELAY_MS, UPLOAD_SAVE_DELAY_MS } from '../../components/SaveStatus.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import { nameFulfilled } from '../../field_fulfillment.js'

// Fixed by the business rule baked into process_data_entries.PAYMENTS_PER_YEAR, not an
// admin-editable catalog, so it's a local constant the same way CLIENT_TYPES is on the other tab.
const LOAN_PAYMENT_FREQUENCIES = [
  { value: 0, label: 'Semanal' },
  { value: 1, label: 'Mensual' },
  { value: 2, label: 'Anual' },
]

const XLSX_CONTENT_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

// Tasa's own starting point -- not a fixed value, just what a brand-new loan opens with.
const DEFAULT_LOAN_RATE = 2.8

// Frecuencia de Pago's own starting point -- Mensual is what almost every loan actually uses.
const DEFAULT_LOAN_PAYMENT_FREQUENCY_ID = 1

// Mirrors process_data_entries.LOAN_CONDITIONS_FIELDS -- Condiciones comerciales' own "X/9".
const LOAN_CONDITIONS_KEYS = [
  'loan_destination_id', 'intended_ciiu_code', 'loan_payment_frequency_id', 'portfolio_id',
  'loan_amount', 'loan_term', 'loan_rate',
]

function countFilled(values, keys) {
  return keys.filter((key) => values[key] !== undefined && values[key] !== null && values[key] !== '').length
}

// Mirrors process_data_entries.map_section_complete's own per-card rule: a codeudor card only
// counts once every one of its fields is filled -- an empty or half-filled card stays out of the
// count instead of showing as "1" just for existing.
function countCompleteEntries(entries, keys) {
  // A just-deleted card is marked null (ReferenceList.removeEntry), not dropped from the object,
  // until the save round-trip clears it out -- still worth filtering out here in the meantime.
  return Object.values(entries).filter((entry) => entry && keys.every((key) => entry[key] !== undefined && entry[key] !== null && entry[key] !== '')).length
}

// Codeudores' own two sub-tabs, in display order: the per-codeudor cards first, then the Excel.
const CODEUDOR_SUBTABS = [
  { key: 'basica', label: 'Información básica' },
  { key: 'financiera', label: 'Información financiera de codeudores' },
]

function isSelfGuarantee(entry) {
  return entry.personal_guarantee_kinship_id === SELF_GUARANTEE_KINSHIP_ID
}

// Mirrors process_data_entries._only_self_guarantee -- the one case where Información financiera
// de codeudores (the XLSX) isn't a separate requirement at all: the sole codeudor IS the client,
// whose own financial info is already covered by Información financiera, so that sub-tab has
// nothing of its own left to ask for and doesn't exist.
function onlySelfGuarantee(entries) {
  const cards = Object.values(entries).filter(Boolean)
  return cards.length === 1 && isSelfGuarantee(cards[0])
}

// Firma personal is always machine-recommended now (process_data_entries._co_debtor_templates adds
// it to every Persona Natural client automatically), never a free officer choice -- so Vínculo locks
// the same way the fields below it already do, purely off isSelfGuarantee.
const GUARANTOR_FIELDS = (kinships, types) => [
  {
    key: 'personal_guarantee_kinship_id',
    label: 'Vínculo',
    type: 'select',
    placeholder: 'Selecciona el vínculo',
    options: kinships,
    disabled: isSelfGuarantee,
    locked: isSelfGuarantee,
  },
  // Firma personal means the codeudor IS the client -- name and document aren't a separate
  // choice, so they're filled from Datos básicos and locked the same way Tipo de codeudor is.
  { key: 'name', label: 'Nombre completo', type: 'text', placeholder: 'Nombre completo', titleCase: true, disabled: isSelfGuarantee, fulfilled: nameFulfilled },
  {
    key: 'personal_guarantee_type_id',
    label: 'Tipo de codeudor',
    type: 'select',
    placeholder: 'Selecciona el tipo',
    // Personal only ever means "this is the client's own signature" -- never a free choice for
    // anyone else's card, and always locked to it (with a lock icon, like Firma personal's own)
    // once Vínculo actually is that.
    options: (entry) => (isSelfGuarantee(entry) ? types : types.filter((type) => type.value !== PERSONAL_GUARANTEE_TYPE_ID)),
    disabled: isSelfGuarantee,
    locked: isSelfGuarantee,
  },
  // A codeudor is always a person, never a company -- NIT never applies.
  { key: 'user_document_type', label: 'Tipo de documento', type: 'select', placeholder: 'Selecciona el tipo de documento', options: NATURAL_DOCUMENT_TYPES, disabled: isSelfGuarantee },
  { key: 'guarantee_document_number', label: 'No. Identificación', type: 'document-number', placeholder: 'Número de identificación', disabled: isSelfGuarantee },
]

// Groups a /files listing by file_type_id the way this screen needs it: 2/3/4 (Garantía images,
// many each) as arrays, 7/10/11 (Certificado de Tradición, Información Codeudores, Seguro contra
// incendios -- one-slot types per uploads.SINGLE_FILE_TYPES) as a single file or null.
function groupFiles(items) {
  const byType = { 2: [], 3: [], 4: [], 7: null, 10: null, 11: null }
  for (const file of items) {
    if (file.file_type_id === 7 || file.file_type_id === 10 || file.file_type_id === 11) byType[file.file_type_id] = file
    else if (byType[file.file_type_id]) byType[file.file_type_id].push(file)
  }
  return byType
}

// insurance_value used to be a manual loan field; now it's auto-calculated (derived.insurance_value)
// and no longer part of the patch schema -- a draft saved before that change can still have it in
// its stored payload, so strip it on load instead of echoing it back into a PATCH that would now be
// rejected as an unknown field.
function withoutLegacyInsuranceValue(loan) {
  const { insurance_value, ...rest } = loan ?? {}
  return rest
}

async function withDownloadUrls(files, token) {
  return Promise.all(files.map((file) =>
    apiFetch(`/files/${file.file_id}/download-url`, { token }).then(({ url }) => ({ file_id: file.file_id, url })),
  ))
}

// Fetched for SingleFileField's eye-preview link/thumbnail. 10 is XLSX -- no "first page" to show
// a thumbnail for, but the download URL still lets its eye button open the file.
async function withDownloadUrl(file, token) {
  if (!file) return null
  const { url } = await apiFetch(`/files/${file.file_id}/download-url`, { token })
  return { ...file, url }
}

// Información Préstamo -- the second of the 3 step-counter tabs. Condiciones comerciales and
// Codeudores count toward completion.percent (compute_completion); the 3 Garantía sections don't
// (a loan only needs some of them, not all), so they render with no completion badge at all.
export default function InformacionPrestamoScreen({
  instance, subprocessId, token, onSelectStep, pendingHighlight,
  completionSections, onCompletionChange, generarActaRef,
  onSaveStatusChange, saveRef,
}) {
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const savingRef = useRef(false)
  // Set when a save is requested while one is already in flight, instead of just dropping it --
  // the in-flight call's own finally below retries once more through saveRef (the latest closure,
  // not this stale one) so the edit that caused the collision doesn't sit unsaved while dirty
  // still gets cleared by the call that beat it to the network.
  const pendingRetryRef = useRef(false)
  const [dirty, setDirty] = useState(false)
  const [open, setOpen] = useState(() => getOpenSections(instance.process_instance_id, 'prestamo') ?? { loan_conditions: true })
  const [derived, setDerived] = useState({})

  const [loan, setLoan] = useState({})
  // Datos básicos' own current payload -- instance.client is only Primer Contacto's stub (name,
  // document) and never picks up a later edit made directly in Datos básicos, so a self-guarantee
  // card needs this one instead to match what the backend's own recommendation already reads.
  const [client, setClient] = useState({})
  const [personalGuarantees, setPersonalGuarantees] = useState({})
  const [propertyGuarantee, setPropertyGuarantee] = useState({})
  const [vehicularGuarantee, setVehicularGuarantee] = useState({})
  const [extraGuarantee, setExtraGuarantee] = useState({})

  const [catalogs, setCatalogs] = useState({
    loanDestinations: [], portfolios: [], personalGuaranteeKinships: [], personalGuaranteeTypes: [], propertyTypes: [], vehicleTypes: [],
  })
  const [files, setFiles] = useState({ 2: [], 3: [], 4: [], 7: null, 10: null, 11: null })
  const [newImageUploadIds, setNewImageUploadIds] = useState({ 2: [], 3: [], 4: [] })
  // Let a screen-wide drop (DropOverlay) feed a file straight into whichever of these is the
  // one relevant right now, without it having to land exactly on that field's own small box.
  const codeudoresFileRef = useRef(null)
  const propertyFileRef = useRef(null)
  const propertyPhotosRef = useRef(null)
  const fireInsuranceFileRef = useRef(null)
  const vehicularPhotosRef = useRef(null)
  const extraPhotosRef = useRef(null)
  const [newSingleUploadIds, setNewSingleUploadIds] = useState({ 7: null, 10: null, 11: null })

  useEffect(() => {
    let cancelled = false
    Promise.all([
      apiFetch(`/process-instances/${instance.process_instance_id}/data`, { token }),
      apiFetch('/catalogs', { token }),
      apiFetch(`/process-instances/${instance.process_instance_id}/files`, { token }),
    ])
      .then(async ([data, { catalogs: allCatalogs }, filesPage]) => {
        if (cancelled) return
        const entry = data.entries.find((item) => item.subprocess_id === subprocessId)
        const payload = entry?.payload ?? {}
        // 2.8 is just the starting point for a brand-new loan, not a fixed value -- a loan_rate
        // already on the payload (including one explicitly cleared to null) always wins.
        setLoan({
          loan_rate: DEFAULT_LOAN_RATE,
          loan_payment_frequency_id: DEFAULT_LOAN_PAYMENT_FREQUENCY_ID,
          ...withoutLegacyInsuranceValue(payload.loan),
        })
        setClient(payload.client ?? {})
        setPersonalGuarantees(payload.personal_guarantees ?? {})
        setPropertyGuarantee(payload.property_guarantee ?? {})
        setVehicularGuarantee(payload.vehicular_guarantee ?? {})
        setExtraGuarantee(payload.extra_guarantee ?? {})
        setDerived(data.derived)
        onCompletionChange(data.completion.sections, data.completion.percent)
        setCatalogs({
          loanDestinations: allCatalogs['loan-destinations'].map((item) => ({ value: item.id, label: item.description })),
          portfolios: allCatalogs.portfolios.map((item) => ({ value: item.id, label: item.description })),
          // Firma personal (the client's own signature) goes first -- the one codeudores
          // recomendados itself can pick automatically, so it's the one most worth seeing first.
          personalGuaranteeKinships: allCatalogs['personal-guarantee-kinships']
            .map((item) => ({ value: item.id, label: item.description }))
            .sort((a, b) => (a.value === SELF_GUARANTEE_KINSHIP_ID ? -1 : b.value === SELF_GUARANTEE_KINSHIP_ID ? 1 : 0)),
          personalGuaranteeTypes: allCatalogs['personal-guarantee-types'].map((item) => ({ value: item.id, label: item.description })),
          propertyTypes: allCatalogs['property-types'].map((item) => ({ value: item.id, label: item.description })),
          vehicleTypes: allCatalogs['vehicle-types'].map((item) => ({ value: item.id, label: item.description })),
        })

        const byType = groupFiles(filesPage.items)
        const [property, vehicular, extra, certificate, codeudores, fireInsurance] = await Promise.all([
          ...[2, 3, 4].map((type) => withDownloadUrls(byType[type], token)),
          withDownloadUrl(byType[7], token),
          withDownloadUrl(byType[10], token),
          withDownloadUrl(byType[11], token),
        ])
        if (!cancelled) setFiles({ 2: property, 3: vehicular, 4: extra, 7: certificate, 10: codeudores, 11: fireInsurance })
      })
      .catch(() => { if (!cancelled) setError('No se pudo cargar la información guardada.') })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [instance.process_instance_id, subprocessId, token])

  // Only one of these 5 accordions is ever open at a time -- codeudor_subtab lives in the same
  // `open` state but isn't one of them, so it survives every toggle instead of being wiped along
  // with whichever accordion was open before. This exclusivity is what lets a dropped file
  // (DropOverlay below) land unambiguously: at most one open accordion ever has a file field.
  function toggleSection(key) {
    setOpen((current) => ({ codeudor_subtab: current.codeudor_subtab, [key]: !current[key] }))
  }

  // Generar Acta clicked before everything required is done: opens and briefly flashes the given
  // section, and leaves a momentary note when that's not the only thing still missing elsewhere.
  // personal_guarantees covers both of Codeudores' own sub-tabs (required_sections.sectionFilled),
  // so landing on it also means picking whichever of the two is actually the one still missing --
  // Información básica itself, or (once that's done) Información financiera de codeudores.
  const [highlightedSection, setHighlightedSection] = useState(null)
  function highlightSection(key, moreLeft) {
    setOpen((current) => ({
      codeudor_subtab: key === 'personal_guarantees'
        ? (completionSections.personal_guarantees ? 'financiera' : 'basica')
        : current.codeudor_subtab,
      [key]: true,
    }))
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

  // Codeudores' own two sub-tabs -- stored alongside the accordion open/closed state above, so
  // it's remembered per instance the same way and needs no separate persistence of its own.
  function selectCodeudorSubTab(tab) {
    setOpen((current) => ({ ...current, codeudor_subtab: tab }))
  }

  // Remembers this instance's last-visited step and, on it, which accordion sections were open --
  // so reopening it from Pendientes lands exactly where it was left, per instance.
  useEffect(() => {
    setLastStep(instance.process_instance_id, 'prestamo')
  }, [instance.process_instance_id])

  useEffect(() => {
    setOpenSections(instance.process_instance_id, 'prestamo', open)
  }, [instance.process_instance_id, open])

  // The header's own Generar Acta button lives in LevantamientoShell, which doesn't have access to
  // this screen's own completionSections/highlightSection -- handing it the latest handler through
  // a ref (instead of lifting all of that state too) is the smaller change. Hoisted above the
  // loading check below (handleGenerarActaClick is a hoisted function declaration, so the forward
  // reference is safe) since hooks can't follow a conditional return.
  useLayoutEffect(() => {
    generarActaRef.current = handleGenerarActaClick
  })

  async function handleDeletePhoto(fileType, fileId) {
    if (!window.confirm('¿Eliminar esta foto? Esta acción no se puede deshacer.')) return
    try {
      const { completion } = await apiFetch(`/process-instances/${instance.process_instance_id}/files/${fileId}`, { method: 'DELETE', token })
      setFiles((current) => ({ ...current, [fileType]: current[fileType].filter((photo) => photo.file_id !== fileId) }))
      onCompletionChange(completion.sections, completion.percent)
    } catch {
      setError('No se pudo eliminar la foto.')
    }
  }

  // SingleFileField already confirms with the user itself before calling this.
  async function handleDeleteSingleFile(fileType) {
    try {
      const { completion } = await apiFetch(`/process-instances/${instance.process_instance_id}/files/${files[fileType].file_id}`, { method: 'DELETE', token })
      setFiles((current) => ({ ...current, [fileType]: null }))
      onCompletionChange(completion.sections, completion.percent)
    } catch {
      setError('No se pudo eliminar el archivo.')
    }
  }

  function updateLoan(key, value) {
    setLoan((current) => ({ ...current, [key]: value }))
    setDirty(true)
  }

  function updateProperty(key, value) {
    setPropertyGuarantee((current) => ({ ...current, [key]: value }))
    setDirty(true)
  }

  function updateVehicular(key, value) {
    setVehicularGuarantee((current) => ({ ...current, [key]: value }))
    setDirty(true)
  }

  function updateExtra(key, value) {
    setExtraGuarantee((current) => ({ ...current, [key]: value }))
    setDirty(true)
  }

  function withDirty(setter) {
    return (value) => {
      setter(value)
      setDirty(true)
    }
  }

  async function handleSave() {
    if (savingRef.current) {
      pendingRetryRef.current = true
      return
    }
    savingRef.current = true
    setError('')
    setSaving(true)
    try {
      const response = await apiFetch(`/process-instances/${instance.process_instance_id}/data/entries/${subprocessId}`, {
        method: 'PATCH',
        token,
        body: {
          loan,
          personal_guarantees: personalGuarantees,
          property_guarantee: propertyGuarantee,
          vehicular_guarantee: vehicularGuarantee,
          extra_guarantee: extraGuarantee,
        },
      })
      // The save can itself change these server-side -- loan.intended_ciiu_code cross-filled from
      // Datos básicos, and personal_guarantees regenerated to match Codeudores recomendados as
      // Condiciones comerciales changes -- so the response's own payload replaces what was just
      // sent rather than leaving the screen showing what it looked like a moment ago.
      setLoan(withoutLegacyInsuranceValue(response.payload.loan))
      setPersonalGuarantees(response.payload.personal_guarantees ?? {})
      setPropertyGuarantee(response.payload.property_guarantee ?? {})
      setVehicularGuarantee(response.payload.vehicular_guarantee ?? {})
      setExtraGuarantee(response.payload.extra_guarantee ?? {})

      const toAttach = [
        ...newImageUploadIds[2].map((uploadId) => ({ uploadId, fileTypeId: 2 })),
        ...newImageUploadIds[3].map((uploadId) => ({ uploadId, fileTypeId: 3 })),
        ...newImageUploadIds[4].map((uploadId) => ({ uploadId, fileTypeId: 4 })),
        ...(newSingleUploadIds[7] ? [{ uploadId: newSingleUploadIds[7], fileTypeId: 7 }] : []),
        ...(newSingleUploadIds[10] ? [{ uploadId: newSingleUploadIds[10], fileTypeId: 10 }] : []),
        ...(newSingleUploadIds[11] ? [{ uploadId: newSingleUploadIds[11], fileTypeId: 11 }] : []),
      ]
      // The PATCH's own completion is already stale for co_debtors the moment file type 10 is
      // attached below -- it reflects file_counts as of the PATCH, before this loop existed. Each
      // attach response carries its own up-to-date completion instead, same as this route always
      // returns; the last one attached is the one that reflects all of them.
      let completion = response.completion
      for (const { uploadId, fileTypeId } of toAttach) {
        const attached = await apiFetch(`/process-instances/${instance.process_instance_id}/files`, {
          method: 'POST',
          token,
          body: { upload_id: uploadId, file_type_id: fileTypeId },
        })
        completion = attached.completion
      }
      if (toAttach.length > 0) {
        const { items } = await apiFetch(`/process-instances/${instance.process_instance_id}/files`, { token })
        const byType = groupFiles(items)
        const [property, vehicular, extra, certificate, codeudores, fireInsurance] = await Promise.all([
          ...[2, 3, 4].map((type) => withDownloadUrls(byType[type], token)),
          withDownloadUrl(byType[7], token),
          withDownloadUrl(byType[10], token),
          withDownloadUrl(byType[11], token),
        ])
        setFiles({ 2: property, 3: vehicular, 4: extra, 7: certificate, 10: codeudores, 11: fireInsurance })
        setNewImageUploadIds({ 2: [], 3: [], 4: [] })
        setNewSingleUploadIds({ 7: null, 10: null, 11: null })
      }

      setDerived(response.derived)
      onCompletionChange(completion.sections, completion.percent)
      setDirty(false)
    } catch (err) {
      if (err.code === 'data_locked') {
        setError('Ya no se puede modificar: el proceso tiene un documento o está completado.')
      } else if (err.code === 'validation_error') {
        setError(err.errors?.[0]?.message ?? 'Hay datos inválidos.')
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

  // A freshly staged file counts as its own reason to save even though these onChange handlers
  // don't mark `dirty` -- FotoRapida also fires once on mount with an empty list, which would
  // otherwise autosave nothing the moment the screen opens.
  const hasNewFiles = newImageUploadIds[2].length > 0 || newImageUploadIds[3].length > 0 || newImageUploadIds[4].length > 0
    || Boolean(newSingleUploadIds[7]) || Boolean(newSingleUploadIds[10]) || Boolean(newSingleUploadIds[11])

  // Autosaves a short pause after the last change instead of waiting for a Guardar click --
  // depending on the fields themselves (not just `dirty`) so a burst of edits keeps resetting the
  // timer with each one's own latest values, rather than firing once on stale data. This only
  // schedules the attempt -- handleSave's own savingRef guard is what actually keeps two
  // overlapping saves from racing each other; gating the schedule itself on `saving` would
  // instead retry a failed save forever, since with nothing about the data having changed, it
  // would just fail the same way every time.
  useEffect(() => {
    if (!dirty && !hasNewFiles) return
    const timeout = setTimeout(() => { handleSave() }, AUTOSAVE_DELAY_MS)
    return () => clearTimeout(timeout)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loan, personalGuarantees, propertyGuarantee, vehicularGuarantee, extraGuarantee, newImageUploadIds, newSingleUploadIds, dirty])

  // The autosave status row (.action-zone) is owned by LevantamientoShell now -- same handoff as
  // Generar Acta above, since it reads this screen's own dirty/saving/error and retries through
  // this screen's own save.
  useLayoutEffect(() => {
    saveRef.current = handleSave
  })
  useEffect(() => {
    onSaveStatusChange({ dirty: dirty || hasNewFiles, saving, error })
  }, [dirty, hasNewFiles, saving, error, onSaveStatusChange])

  // A finished upload is its own "I'm done with this" moment, same as leaving a field -- saves on
  // UPLOAD_SAVE_DELAY_MS instead of waiting out the rest of AUTOSAVE_DELAY_MS alongside typed
  // fields. Skips the mount-time run (FotoRapida/SingleFileField's onChange firing once with
  // nothing staged, same reason the debounce effect above excludes that moment too).
  const uploadsMountedRef = useRef(false)
  useEffect(() => {
    if (!uploadsMountedRef.current) {
      uploadsMountedRef.current = true
      return
    }
    if (!hasNewFiles) return
    const timeout = setTimeout(() => { handleSave() }, UPLOAD_SAVE_DELAY_MS)
    return () => clearTimeout(timeout)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [newImageUploadIds, newSingleUploadIds])

  // Leaving a field is as clear a "done with this edit" signal as leaving the screen entirely --
  // saves right away instead of waiting out AUTOSAVE_DELAY_MS. React's onBlur bubbles (it's
  // synthesized from focusout, unlike the native non-bubbling blur event), so this one handler on
  // the form's own root catches it leaving any field inside.
  function handleBlur() {
    if (dirty) handleSave()
  }

  // Best-effort save the moment this tab stops being the visible one -- see the same listener in
  // InformacionClienteScreen for the full reasoning (switching tabs/apps, minimizing, and,
  // less reliably, closing the tab or browser outright).
  const unsavedRef = useRef(false)
  unsavedRef.current = dirty || hasNewFiles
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

  // The sole codeudor is the client's own signature -- Información financiera de codeudores has
  // nothing of its own to ask for, so it isn't offered as a sub-tab at all (and never the one
  // landed on), regardless of which sub-tab was open the last time this had more than one card.
  const skipCodeudorFinancials = onlySelfGuarantee(personalGuarantees)
  const codeudorSubTabs = skipCodeudorFinancials ? CODEUDOR_SUBTABS.filter((tab) => tab.key !== 'financiera') : CODEUDOR_SUBTABS
  const codeudorSubTab = skipCodeudorFinancials ? 'basica' : (open.codeudor_subtab ?? 'basica')

  // Each Garantía section is entirely optional on its own (mandatory={false} on its own
  // AccordionSection) -- but process_data_entries.compute_completion only ever counts one as done
  // once every one of its own fields AND files is there, so the moment any of them has something,
  // the rest stop being optional in practice. anyFilled below is that same "has this one been
  // started at all" check, fields and files together, so every field in the group turns red
  // together instead of leaving the person to guess which ones still block it.
  const hasAnyValue = (fields) => Object.values(fields).some((value) => value !== undefined && value !== null && String(value).trim() !== '')
  const anyPropertyFilled = hasAnyValue(propertyGuarantee)
    || !!files[7] || !!files[11] || files[2].length > 0
    || !!newSingleUploadIds[7] || !!newSingleUploadIds[11] || newImageUploadIds[2].length > 0
  const anyVehicularFilled = hasAnyValue(vehicularGuarantee) || files[3].length > 0 || newImageUploadIds[3].length > 0
  const anyExtraFilled = hasAnyValue(extraGuarantee) || files[4].length > 0 || newImageUploadIds[4].length > 0

  // What a file dropped anywhere on the screen should land on, if anything -- exactly the one
  // open accordion's own field(s), since toggleSection above never leaves more than one open.
  // Codeudores only has a file field once its own banner has given way to the sub-tabs
  // (completionSections.loan_conditions) and "Información financiera de codeudores" is showing.
  // Garantía - Bien Inmueble pairs a PDF field with a photo gallery -- told apart by the dragged
  // file's own type (isImage/isPdf), not by making the person choose between them.
  const dropTargets = (open.personal_guarantees && completionSections.loan_conditions && codeudorSubTab === 'financiera')
    ? [{
        key: 'co_debtors',
        label: 'Información Codeudores',
        onDrop: (files) => codeudoresFileRef.current?.acceptFile(files[0]),
      }]
    : open.property_guarantee
    ? [
        {
          key: 'property_guarantee',
          label: 'Certificado de Tradición y Libertad',
          accept: isPdf,
          onDrop: (files) => propertyFileRef.current?.acceptFile(files[0]),
        },
        {
          key: 'property_fire_insurance',
          label: 'Seguro contra incendios',
          accept: isPdf,
          onDrop: (files) => fireInsuranceFileRef.current?.acceptFile(files[0]),
        },
        {
          key: 'property_photos',
          label: 'Fotos del inmueble',
          accept: isImage,
          onDrop: (files) => propertyPhotosRef.current?.acceptFiles(files),
        },
      ]
    : open.vehicular_guarantee
    ? [{
        key: 'vehicular_photos',
        label: 'Fotos del vehículo',
        onDrop: (files) => vehicularPhotosRef.current?.acceptFiles(files),
      }]
    : open.extra_guarantee
    ? [{
        key: 'extra_photos',
        label: 'Fotos de la prenda',
        onDrop: (files) => extraPhotosRef.current?.acceptFiles(files),
      }]
    : []

  function handleGenerarActaClick() {
    const target = findGenerarActaTarget(completionSections)
    if (!target) {
      onSelectStep('acta', undefined, true)
    } else if (target.step === 'prestamo') {
      highlightSection(target.section, target.moreLeft)
    } else {
      onSelectStep(target.step, undefined, false, { section: target.section, moreLeft: target.moreLeft })
    }
  }

  const codeudoresAccordion = (
        <AccordionSection
          key="codeudores"
          title="Codeudores"
          mandatory
          complete={!!completionSections.personal_guarantees && !!completionSections.co_debtors}
          count={countCompleteEntries(personalGuarantees, GUARANTOR_FIELDS(catalogs.personalGuaranteeKinships, catalogs.personalGuaranteeTypes).map((field) => field.key))}
          open={!!open.personal_guarantees}
          onToggle={() => toggleSection('personal_guarantees')}
          highlighted={highlightedSection === 'personal_guarantees'}
        >
          {!completionSections.loan_conditions ? (
            <div className="codeudor-banner">
              <i className="fi fi-rr-info" aria-hidden="true" />
              <div>
                <p className="text-body-small">Completa &quot;Condiciones comerciales&quot; para incluir a los codeudores.</p>
              </div>
            </div>
          ) : (
            <>
              {derived.recommended_co_debtors && (
                <div className="codeudor-banner">
                  <i className="fi fi-rr-info" aria-hidden="true" />
                  <div>
                    <p className="text-body-small"><strong>Codeuda mínima</strong></p>
                    <p className="text-body-small">{derived.recommended_co_debtors.message}</p>
                  </div>
                </div>
              )}
              {codeudorSubTabs.length > 1 && (
                <div className="codeudor-subtabs">
                  {codeudorSubTabs.map((tab) => (
                    <button
                      key={tab.key}
                      type="button"
                      className={`step-item${codeudorSubTab === tab.key ? ' step-item-active' : ''}`}
                      onClick={() => selectCodeudorSubTab(tab.key)}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>
              )}
              {codeudorSubTab === 'financiera' ? (
                <SingleFileField
                  ref={codeudoresFileRef}
                  mandatory
                  token={token}
                  fileTypeId={10}
                  accept=".xlsx"
                  contentType={XLSX_CONTENT_TYPE}
                  existingFile={files[10]}
                  onChange={(uploadId) => setNewSingleUploadIds((current) => ({ ...current, 10: uploadId }))}
                  onDelete={() => handleDeleteSingleFile(10)}
                />
              ) : (
                <ReferenceList
                  entries={personalGuarantees}
                  onChange={withDirty(setPersonalGuarantees)}
                  fields={GUARANTOR_FIELDS(catalogs.personalGuaranteeKinships, catalogs.personalGuaranteeTypes)}
                  itemLabel="Codeudor"
                  selfGuaranteeIdentity={{
                    name: client.client_name,
                    user_document_type: client.user_document_type,
                    guarantee_document_number: client.client_document_number,
                  }}
                />
              )}
            </>
          )}
        </AccordionSection>
  )

  const propertyGuaranteeAccordion = (
        <AccordionSection
          key="property-guarantee"
          title="Garantía - Bien Inmueble"
          mandatory={false}
          complete={completionSections.property_guarantee || undefined}
          count={completionSections.property_guarantee ? 1 : 0}
          open={!!open.property_guarantee}
          onToggle={() => toggleSection('property_guarantee')}
          highlighted={highlightedSection === 'property_guarantee'}
        >
          <div className="field-grid">
            <SelectField
              label="Tipo Inmueble"
              mandatory={anyPropertyFilled}
              placeholder="Selecciona el tipo de inmueble"
              value={propertyGuarantee.property_type_id ?? ''}
              onChange={(event) => updateProperty('property_type_id', Number(event.target.value))}
              options={catalogs.propertyTypes}
            />
            <MatriculaInmobiliariaField
              label="No. Matrícula"
              mandatory={anyPropertyFilled}
              placeholder="050-1234567"
              value={propertyGuarantee.property_registration_number ?? ''}
              onChange={(digits) => updateProperty('property_registration_number', digits)}
            />
            <CurrencyField
              label="Valor comercial"
              mandatory={anyPropertyFilled}
              placeholder="0"
              value={propertyGuarantee.property_commercial_value ?? ''}
              onChange={(value) => updateProperty('property_commercial_value', value)}
            />
            <CurrencyField
              label="Valor catastral"
              mandatory={anyPropertyFilled}
              placeholder="0"
              value={propertyGuarantee.property_cadastral_value ?? ''}
              onChange={(value) => updateProperty('property_cadastral_value', value)}
            />
            <CurrencyField
              label="Valor seguro contra incendios"
              mandatory={anyPropertyFilled}
              placeholder="0"
              value={propertyGuarantee.fire_insurance_value ?? ''}
              onChange={(value) => updateProperty('fire_insurance_value', value)}
            />
            <div className="field-grid-full">
              <TextField
                label="Descripción"
                mandatory={anyPropertyFilled}
                placeholder="Descripción del inmueble"
                value={propertyGuarantee.description ?? ''}
                onChange={(event) => updateProperty('description', event.target.value)}
              />
            </div>
          </div>
          <div className="field-section-divider" />
          <div className="field-grid">
            <SingleFileField
              ref={propertyFileRef}
              label="Cert. Tradición y Libertad"
              mandatory={anyPropertyFilled}
              token={token}
              fileTypeId={7}
              accept="application/pdf"
              contentType="application/pdf"
              existingFile={files[7]}
              onChange={(uploadId) => setNewSingleUploadIds((current) => ({ ...current, 7: uploadId }))}
              onDelete={() => handleDeleteSingleFile(7)}
            />
            <SingleFileField
              ref={fireInsuranceFileRef}
              label="Seguro contra incendios"
              mandatory={anyPropertyFilled}
              token={token}
              fileTypeId={11}
              accept="application/pdf"
              contentType="application/pdf"
              existingFile={files[11]}
              onChange={(uploadId) => setNewSingleUploadIds((current) => ({ ...current, 11: uploadId }))}
              onDelete={() => handleDeleteSingleFile(11)}
            />
          </div>
          <div className="field-section-divider" />
          <FotoRapida
            ref={propertyPhotosRef}
            key={files[2].length}
            mandatory={anyPropertyFilled}
            token={token}
            fileTypeId={2}
            onChange={(ids) => setNewImageUploadIds((current) => ({ ...current, 2: ids }))}
            existingPhotos={files[2]}
            onDeleteExisting={(fileId) => handleDeletePhoto(2, fileId)}
          />
        </AccordionSection>
  )

  return (
    <>
      <DropOverlay targets={dropTargets} />
      <div className="subtabs-container" onBlur={handleBlur}>
        <AccordionSection
          title="Condiciones comerciales"
          complete={!!completionSections.loan_conditions}
          progress={[countFilled(loan, LOAN_CONDITIONS_KEYS), LOAN_CONDITIONS_KEYS.length]}
          open={!!open.loan_conditions}
          onToggle={() => toggleSection('loan_conditions')}
          highlighted={highlightedSection === 'loan_conditions'}
        >
          <div className="field-grid">
            <div className="field-grid-full">
              <TextField
                label="Número de Pagaré"
                mandatory={false}
                value={derived.external_loan_number ?? ''}
                disabled
                readOnly
                onChange={() => {}}
              />
            </div>
          </div>

          <div className="field-section-divider" />
          <div className="field-grid">
            <SelectField
              label="Portafolio"
              placeholder="Selecciona un portafolio"
              value={loan.portfolio_id ?? ''}
              onChange={(event) => updateLoan('portfolio_id', Number(event.target.value))}
              options={catalogs.portfolios}
            />
            <SelectField
              label="Destino"
              placeholder="Selecciona el destino"
              value={loan.loan_destination_id ?? ''}
              onChange={(event) => updateLoan('loan_destination_id', Number(event.target.value))}
              options={catalogs.loanDestinations}
            />
            <div className="field-grid-full">
              <CiiuField
                label="Actividad Comercial del Préstamo"
                value={loan.intended_ciiu_code ?? ''}
                onChange={(code) => updateLoan('intended_ciiu_code', code)}
                token={token}
              />
            </div>
          </div>

          <div className="field-section-divider" />
          <div className="field-grid">
            <CurrencyField label="Monto" placeholder="0" value={loan.loan_amount ?? ''} onChange={(value) => updateLoan('loan_amount', value)} />
            <TextField
              label="Plazo (meses)"
              type="number"
              placeholder="Número de meses"
              value={loan.loan_term ?? ''}
              onChange={(event) => updateLoan('loan_term', event.target.value === '' ? null : Number(event.target.value))}
            />
            <PercentageField
              label="Tasa"
              placeholder="0.0"
              value={loan.loan_rate ?? ''}
              onChange={(value) => updateLoan('loan_rate', value)}
            />
            <CurrencyField
              label="Valor del seguro de vida"
              value={derived.insurance_value ?? ''}
              disabled
              readOnly
              onChange={() => {}}
            />
            <CurrencyField
              label="Seguro contra incendios por cuota"
              mandatory={false}
              value={derived.fire_insurance_fee ?? ''}
              disabled
              readOnly
              onChange={() => {}}
            />
          </div>

          <div className="field-section-divider" />
          <div className="field-grid">
            <SelectField
              label="Frecuencia de Pago"
              placeholder="Selecciona la frecuencia"
              value={loan.loan_payment_frequency_id ?? ''}
              onChange={(event) => updateLoan('loan_payment_frequency_id', Number(event.target.value))}
              options={LOAN_PAYMENT_FREQUENCIES}
            />
            <CurrencyField label="Estimación de cuota" mandatory={false} value={derived.monthly_fee ?? ''} disabled readOnly onChange={() => {}} />
          </div>
        </AccordionSection>

        {codeudoresAccordion}
        {propertyGuaranteeAccordion}

        <AccordionSection
          title="Garantía - Vehículo Prendado"
          mandatory={false}
          complete={completionSections.vehicular_guarantee || undefined}
          count={completionSections.vehicular_guarantee ? 1 : 0}
          open={!!open.vehicular_guarantee}
          onToggle={() => toggleSection('vehicular_guarantee')}
        >
          <div className="field-grid">
            <SelectField
              label="Tipo Vehículo"
              mandatory={anyVehicularFilled}
              placeholder="Selecciona el tipo de vehículo"
              value={vehicularGuarantee.vehicle_type_id ?? ''}
              onChange={(event) => updateVehicular('vehicle_type_id', Number(event.target.value))}
              options={catalogs.vehicleTypes}
            />
            <LicensePlateField
              label="No. Placa"
              mandatory={anyVehicularFilled}
              value={vehicularGuarantee.license_plate ?? ''}
              vehicleTypeId={vehicularGuarantee.vehicle_type_id}
              onChange={(value) => updateVehicular('license_plate', value)}
            />
            <CurrencyField
              label="Valor de mercado"
              mandatory={anyVehicularFilled}
              placeholder="0"
              value={vehicularGuarantee.market_value ?? ''}
              onChange={(value) => updateVehicular('market_value', value)}
            />
            <CurrencyField
              label="Valor real"
              mandatory={anyVehicularFilled}
              placeholder="0"
              value={vehicularGuarantee.real_value ?? ''}
              onChange={(value) => updateVehicular('real_value', value)}
            />
            <div className="field-grid-full">
              <TextField
                label="Descripción"
                mandatory={anyVehicularFilled}
                placeholder="Descripción del vehículo"
                value={vehicularGuarantee.description ?? ''}
                onChange={(event) => updateVehicular('description', event.target.value)}
              />
            </div>
          </div>
          <FotoRapida
            ref={vehicularPhotosRef}
            mandatory={anyVehicularFilled}
            key={files[3].length}
            token={token}
            fileTypeId={3}
            onChange={(ids) => setNewImageUploadIds((current) => ({ ...current, 3: ids }))}
            existingPhotos={files[3]}
            onDeleteExisting={(fileId) => handleDeletePhoto(3, fileId)}
          />
        </AccordionSection>

        <AccordionSection
          title="Garantía - Otras prendas"
          mandatory={false}
          complete={completionSections.extra_guarantee || undefined}
          count={completionSections.extra_guarantee ? 1 : 0}
          open={!!open.extra_guarantee}
          onToggle={() => toggleSection('extra_guarantee')}
        >
          <div className="field-grid">
            <TextField
              label="Identificación"
              mandatory={anyExtraFilled}
              placeholder="Número de identificación"
              value={extraGuarantee.identification_number ?? ''}
              onChange={(event) => updateExtra('identification_number', event.target.value)}
            />
            <CurrencyField
              label="Valor de mercado"
              mandatory={anyExtraFilled}
              placeholder="0"
              value={extraGuarantee.market_value ?? ''}
              onChange={(value) => updateExtra('market_value', value)}
            />
            <CurrencyField
              label="Valor real"
              mandatory={anyExtraFilled}
              placeholder="0"
              value={extraGuarantee.real_value ?? ''}
              onChange={(value) => updateExtra('real_value', value)}
            />
            <div className="field-grid-full">
              <TextField
                label="Descripción"
                mandatory={anyExtraFilled}
                placeholder="Descripción de la prenda"
                value={extraGuarantee.description ?? ''}
                onChange={(event) => updateExtra('description', event.target.value)}
              />
            </div>
          </div>
          <FotoRapida
            ref={extraPhotosRef}
            mandatory={anyExtraFilled}
            key={files[4].length}
            token={token}
            fileTypeId={4}
            onChange={(ids) => setNewImageUploadIds((current) => ({ ...current, 4: ids }))}
            existingPhotos={files[4]}
            onDeleteExisting={(fileId) => handleDeletePhoto(4, fileId)}
          />
        </AccordionSection>
      </div>
    </>
  )
}