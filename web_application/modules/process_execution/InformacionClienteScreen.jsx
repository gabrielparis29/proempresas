import { useEffect, useState } from 'react'
import { apiFetch } from '../../api.js'
import { DOCUMENT_TYPES, documentNumberError } from '../../document_number.js'
import NavBar from '../../components/NavBar.jsx'
import TextField from '../../components/TextField.jsx'
import SelectField from '../../components/SelectField.jsx'
import DateField from '../../components/DateField.jsx'
import BooleanField from '../../components/BooleanField.jsx'
import CiiuField from '../../components/CiiuField.jsx'
import AccordionSection from '../../components/AccordionSection.jsx'
import StepCounter from '../../components/StepCounter.jsx'
import ReferenceList from '../../components/ReferenceList.jsx'
import FotoRapida from '../../components/FotoRapida.jsx'
import Label from '../../components/Label.jsx'

const ACTIVITY_PHOTO_FILE_TYPE = 1

// Mirrors application_backend's CLIENT_TYPE_OF_DOCUMENT -- only used here to pick a sensible
// default for the Tipo de cliente toggle from the document type Primer Contacto already set,
// before this screen's own entry (if any) has its own client_type_id saved.
const CLIENT_TYPE_OF_DOCUMENT = { 0: 1, 1: 0, 2: 0 }
const CLIENT_TYPES = [{ value: 0, label: 'Natural' }, { value: 1, label: 'Jurídico' }]
const NATURAL_DOCUMENT_TYPES = DOCUMENT_TYPES.filter((type) => type.value !== 0)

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
  { key: 'reference_name', label: 'Nombre', type: 'text' },
  { key: 'reference_contact_number', label: 'Teléfono de contacto', type: 'text' },
  { key: 'reference_occupation', label: 'Ocupación', type: 'text' },
  { key: 'kinship_id', label: 'Parentesco', type: 'select', options: kinships },
  { key: 'observations', label: 'Observaciones', type: 'text', fullWidth: true },
]

const SECTOR_FIELDS = [
  { key: 'name', label: 'Nombre', type: 'text' },
  { key: 'reference_address', label: 'Dirección de referencia', type: 'text' },
  { key: 'observations', label: 'Observaciones', type: 'text', fullWidth: true },
]

const COMMERCIAL_FIELDS = (paymentMethods) => [
  { key: 'name', label: 'Nombre', type: 'text' },
  { key: 'reference_address', label: 'Dirección de referencia', type: 'text' },
  { key: 'reference_contact_number', label: 'Teléfono de contacto', type: 'text' },
  { key: 'reference_business_relation', label: 'Relación comercial', type: 'text' },
  { key: 'reference_birth_date', label: 'Fecha de nacimiento', type: 'date' },
  { key: 'payment_method_id', label: 'Forma de pago', type: 'select', options: paymentMethods },
  { key: 'reference_amount', label: 'Monto de referencia', type: 'number' },
  { key: 'observations', label: 'Observaciones', type: 'text', fullWidth: true },
]

// instance is the PendingItem Reanudar already has (process, client, process_instance_id);
// subprocessId comes from the resume() call HomeScreen made to get here (Levantamiento's own
// subprocess_id), since the PATCH route needs it.
export default function InformacionClienteScreen({ instance, subprocessId, token, onBack, onSelectStep }) {
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [dirty, setDirty] = useState(false)
  const [open, setOpen] = useState({ basic_data: true })
  const [completionSections, setCompletionSections] = useState({})

  const [client, setClient] = useState({})
  const [qualitativeReport, setQualitativeReport] = useState({})
  const [familyReferences, setFamilyReferences] = useState({})
  const [sectorReferences, setSectorReferences] = useState({})
  const [commercialReferences, setCommercialReferences] = useState({})

  const [existingPhotos, setExistingPhotos] = useState([])
  const [newUploadIds, setNewUploadIds] = useState([])
  const [catalogs, setCatalogs] = useState({ kinships: [], paymentMethods: [] })

  useEffect(() => {
    let cancelled = false
    Promise.all([
      apiFetch(`/process-instances/${instance.process_instance_id}/data`, { token }),
      apiFetch('/catalogs', { token }),
      apiFetch(`/process-instances/${instance.process_instance_id}/files?file_type_id=${ACTIVITY_PHOTO_FILE_TYPE}`, { token })
        .then(({ items }) => Promise.all(items.map((file) =>
          apiFetch(`/files/${file.file_id}/download-url`, { token }).then(({ url }) => ({ file_id: file.file_id, url })),
        ))),
    ])
      .then(([data, { catalogs: allCatalogs }, photos]) => {
        if (cancelled) return
        const entry = data.entries.find((item) => item.subprocess_id === subprocessId)
        const payload = entry?.payload ?? {}
        setClient(payload.client ?? {})
        setQualitativeReport(payload.qualitative_report ?? {})
        setFamilyReferences(payload.family_references ?? {})
        setSectorReferences(payload.sector_references ?? {})
        setCommercialReferences(payload.commercial_references ?? {})
        setCompletionSections(data.completion.sections)
        setCatalogs({
          kinships: allCatalogs.kinships.map((item) => ({ value: item.id, label: item.description })),
          paymentMethods: allCatalogs['payment-methods'].map((item) => ({ value: item.id, label: item.description })),
        })
        setExistingPhotos(photos)
      })
      .catch(() => { if (!cancelled) setError('No se pudo cargar la información guardada.') })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [instance.process_instance_id, subprocessId, token])

  function toggleSection(key) {
    setOpen((current) => ({ ...current, [key]: !current[key] }))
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
    setError('')
    setSaving(true)
    try {
      const response = await apiFetch(`/process-instances/${instance.process_instance_id}/data/entries/${subprocessId}`, {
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
      for (const uploadId of newUploadIds) {
        await apiFetch(`/process-instances/${instance.process_instance_id}/files`, {
          method: 'POST',
          token,
          body: { upload_id: uploadId, file_type_id: ACTIVITY_PHOTO_FILE_TYPE },
        })
      }
      if (newUploadIds.length > 0) {
        const { items } = await apiFetch(`/process-instances/${instance.process_instance_id}/files?file_type_id=${ACTIVITY_PHOTO_FILE_TYPE}`, { token })
        const photos = await Promise.all(items.map((file) =>
          apiFetch(`/files/${file.file_id}/download-url`, { token }).then(({ url }) => ({ file_id: file.file_id, url })),
        ))
        setExistingPhotos(photos)
        setNewUploadIds([])
      }
      setCompletionSections(response.completion.sections)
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
    }
  }

  if (loading) {
    return (
      <>
        <NavBar onBack={onBack} />
        <div className="screen-wide">
          <p className="text-body-small">Cargando…</p>
        </div>
      </>
    )
  }

  return (
    <>
      <NavBar onBack={onBack} />
      <div className="screen-wide">
        <div className="data-header">
          <span className="text-heading data-header-process">{instance.process.name}</span>
          <span className="text-body text-muted">{instance.client.client_name}</span>
        </div>

        <StepCounter active="cliente" onSelect={onSelectStep} />

        <AccordionSection
          title="Datos básicos"
          complete={!!completionSections.basic_data}
          open={!!open.basic_data}
          onToggle={() => toggleSection('basic_data')}
        >
          <div className="field-grid">
            <SelectField
              label="Tipo de cliente"
              value={clientTypeId}
              onChange={(event) => handleClientTypeChange(Number(event.target.value))}
              options={CLIENT_TYPES}
            />
            <TextField label="Nombre" value={client.client_name ?? ''} onChange={(event) => updateClient('client_name', event.target.value)} />
            {isJuridico ? (
              <TextField
                label="NIT"
                value={client.client_document_number ?? ''}
                onChange={(event) => updateClient('client_document_number', event.target.value)}
                error={docError}
              />
            ) : (
              <>
                <SelectField
                  label="Tipo del documento"
                  value={client.user_document_type ?? 1}
                  onChange={(event) => updateClient('user_document_type', Number(event.target.value))}
                  options={NATURAL_DOCUMENT_TYPES}
                />
                <TextField
                  label="Número del Documento"
                  value={client.client_document_number ?? ''}
                  onChange={(event) => updateClient('client_document_number', event.target.value)}
                  error={docError}
                />
              </>
            )}
            <DateField
              label={isJuridico ? 'Fecha de fundación' : 'Fecha de nacimiento'}
              value={client.birth_date ?? ''}
              onChange={(event) => updateClient('birth_date', event.target.value)}
            />
            <CiiuField
              label="Código CIIU"
              value={client.client_ciiu_code ?? ''}
              onChange={(code) => updateClient('client_ciiu_code', code)}
              token={token}
            />
            <TextField
              label="Correo electrónico"
              type="email"
              value={client.client_email ?? ''}
              onChange={(event) => updateClient('client_email', event.target.value)}
            />
            <TextField
              label="Número de Celular"
              value={client.client_contact_number ?? ''}
              onChange={(event) => updateClient('client_contact_number', event.target.value)}
            />
            <TextField
              label="Dirección principal"
              value={client.client_main_address ?? ''}
              onChange={(event) => updateClient('client_main_address', event.target.value)}
            />
            <TextField
              label="Estatura R. Legal (cm)"
              type="number"
              value={client.client_height ?? ''}
              onChange={(event) => updateClient('client_height', Number(event.target.value))}
            />
            <TextField
              label="Peso R. Legal (kg)"
              type="number"
              value={client.client_weight ?? ''}
              onChange={(event) => updateClient('client_weight', Number(event.target.value))}
            />
            <BooleanField
              label="¿Posee propiedad raíz?"
              value={client.owns_real_estate ?? null}
              onChange={(value) => updateClient('owns_real_estate', value)}
            />
          </div>
        </AccordionSection>

        <AccordionSection
          title="Informe cualitativo"
          complete={!!completionSections.qualitative_report}
          open={!!open.qualitative_report}
          onToggle={() => toggleSection('qualitative_report')}
        >
          {QUALITATIVE_FIELDS.map((field, index) => (
            <div className="field" key={field.key}>
              <Label>
                {index + 1}. {field.title} {field.hint && <span className="text-muted">{field.hint}</span>}
              </Label>
              <input
                className="field-input"
                value={qualitativeReport[field.key] ?? ''}
                onChange={(event) => updateQualitative(field.key, event.target.value)}
              />
            </div>
          ))}
        </AccordionSection>

        <AccordionSection
          title="Fotos de la actividad"
          complete={!!completionSections.activity_photos}
          open={!!open.activity_photos}
          onToggle={() => toggleSection('activity_photos')}
        >
          {existingPhotos.length > 0 && (
            <div className="foto-rapida">
              {existingPhotos.map((photo) => (
                <div key={photo.file_id} className="foto-rapida-item">
                  <img src={photo.url} alt="" className="foto-rapida-thumb" />
                </div>
              ))}
            </div>
          )}
          <FotoRapida token={token} onChange={setNewUploadIds} />
        </AccordionSection>

        <AccordionSection
          title="Referencias familiares"
          complete={!!completionSections.family_references}
          open={!!open.family_references}
          onToggle={() => toggleSection('family_references')}
        >
          <ReferenceList entries={familyReferences} onChange={withDirty(setFamilyReferences)} fields={FAMILY_FIELDS(catalogs.kinships)} />
        </AccordionSection>

        <AccordionSection
          title="Referencias del sector"
          complete={!!completionSections.sector_references}
          open={!!open.sector_references}
          onToggle={() => toggleSection('sector_references')}
        >
          <ReferenceList entries={sectorReferences} onChange={withDirty(setSectorReferences)} fields={SECTOR_FIELDS} />
        </AccordionSection>

        <AccordionSection
          title="Referencias comerciales"
          complete={!!completionSections.commercial_references}
          open={!!open.commercial_references}
          onToggle={() => toggleSection('commercial_references')}
        >
          <ReferenceList
            entries={commercialReferences}
            onChange={withDirty(setCommercialReferences)}
            fields={COMMERCIAL_FIELDS(catalogs.paymentMethods)}
          />
        </AccordionSection>

        {error && <p className="field-error">{error}</p>}

        <div className="action-zone">
          <button type="button" className="btn-primary" disabled={!dirty || saving} onClick={handleSave}>
            <i className="fi fi-rr-check" aria-hidden="true" />
            {saving ? 'Guardando…' : 'Guardar'}
          </button>
        </div>
      </div>
    </>
  )
}