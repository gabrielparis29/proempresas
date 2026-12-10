import { useState } from 'react'
import { apiFetch } from '../../api.js'
import { NATURAL_DOCUMENT_TYPES, documentNumberError } from '../../document_number.js'
import { titleCase } from '../../text_format.js'
import NavBar from '../../components/NavBar.jsx'
import BackButton from '../../components/BackButton.jsx'
import TextField from '../../components/TextField.jsx'
import SelectField from '../../components/SelectField.jsx'
import DocumentNumberField from '../../components/DocumentNumberField.jsx'
import PhoneField from '../../components/PhoneField.jsx'

// POST /users only accepts tier_code 1 (Ejecutivo) -- an Administrador is the only one who
// can reach this screen, and they can only create Ejecutivo accounts.
const TIER_OPTIONS = [{ value: 1, label: '1 - Ejecutivo' }]

const DUPLICATE_FIELD_LABELS = {
  email: 'correo electrónico',
  contact_number: 'número de celular',
  document_number: 'número de identificación',
}

export default function CreateUserScreen({ token, onBack, onSent, onHome }) {
  const [name, setName] = useState('')
  const [userDocumentType, setUserDocumentType] = useState(1)
  const [documentNumber, setDocumentNumber] = useState('')
  const [email, setEmail] = useState('')
  const [contactNumber, setContactNumber] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const docError = documentNumberError(userDocumentType, documentNumber)
  const canSubmit = name.trim() && documentNumber && !docError && email && contactNumber

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setLoading(true)
    try {
      await apiFetch('/users', {
        method: 'POST',
        token,
        body: {
          name: name.trim(),
          user_document_type: userDocumentType,
          document_number: documentNumber,
          tier_code: 1,
          email,
          contact_number: contactNumber,
        },
      })
      onSent?.()
    } catch (err) {
      if (err.code === 'duplicate_user') {
        setError(`Ya existe un usuario con este ${DUPLICATE_FIELD_LABELS[err.field] ?? 'dato'}.`)
      } else if (err.code === 'validation_error') {
        setError(err.errors?.[0]?.message ?? 'Hay datos inválidos.')
      } else {
        setError('No se pudo crear el usuario.')
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      <NavBar onHome={onHome} />
      <form onSubmit={handleSubmit} className="screen">
        <div className="screen-header screen-header-center">
          <BackButton onBack={onBack} />
          <i className="fi fi-rr-book" aria-hidden="true" />
          <h1 className="text-heading">Crear usuario</h1>
        </div>

        <TextField label="Nombre" value={name} onChange={(event) => setName(titleCase(event.target.value))} />
        <SelectField
          label="Tipo Documento"
          value={userDocumentType}
          onChange={(event) => setUserDocumentType(Number(event.target.value))}
          options={NATURAL_DOCUMENT_TYPES}
        />
        <DocumentNumberField
          label="Número de identificación"
          documentType={userDocumentType}
          value={documentNumber}
          onChange={setDocumentNumber}
          error={docError}
        />
        <SelectField label="Tier" value={1} disabled options={TIER_OPTIONS} />
        <TextField
          label="Correo electrónico"
          type="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />
        <PhoneField label="Número de celular" value={contactNumber} onChange={setContactNumber} />

        {error && <p className="field-error">{error}</p>}

        <div className="action-zone">
          <button type="submit" className="btn-primary" disabled={!canSubmit || loading}>
            <i className="fi fi-rr-envelope" aria-hidden="true" />
            {loading ? 'Enviando…' : 'Enviar enlace'}
          </button>
        </div>
      </form>
    </>
  )
}