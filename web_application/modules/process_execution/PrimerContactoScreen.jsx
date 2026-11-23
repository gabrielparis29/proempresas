import { useState } from 'react'
import { apiFetch } from '../../api.js'
import { DOCUMENT_TYPES, documentNumberError } from '../../document_number.js'
import NavBar from '../../components/NavBar.jsx'
import TextField from '../../components/TextField.jsx'
import SelectField from '../../components/SelectField.jsx'
import Label from '../../components/Label.jsx'
import FotoRapida from '../../components/FotoRapida.jsx'

export default function PrimerContactoScreen({ processId, token, onSaved }) {
  const [clientName, setClientName] = useState('')
  const [userDocumentType, setUserDocumentType] = useState(1)
  const [documentNumber, setDocumentNumber] = useState('')
  const [uploadIds, setUploadIds] = useState([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const docError = documentNumberError(userDocumentType, documentNumber)
  const canSubmit = clientName.trim() && documentNumber && !docError

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setLoading(true)
    try {
      await apiFetch('/process-instances', {
        method: 'POST',
        token,
        body: {
          process_id: processId,
          client: {
            client_name: clientName.trim(),
            user_document_type: userDocumentType,
            client_document_number: documentNumber,
          },
          upload_ids: uploadIds,
        },
      })
      onSaved()
    } catch (err) {
      if (err.code === 'client_exists') {
        setError(
          err.process_instance_id
            ? 'Este cliente ya tiene una visita en curso.'
            : 'Ya existe un cliente con este número de documento.',
        )
      } else if (err.code === 'validation_error') {
        setError(err.errors?.[0]?.message ?? 'Hay datos inválidos.')
      } else if (err.code === 'viewport_rule') {
        setError('Primer contacto solo está disponible desde el teléfono.')
      } else {
        setError('No se pudo guardar el contacto.')
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      <NavBar />
      <form onSubmit={handleSubmit} className="screen">
        <div className="screen-header">
          <i className="fi fi-rr-user-add" aria-hidden="true" />
          <h1 className="text-heading">Primer contacto</h1>
        </div>

        <TextField label="Nombre" value={clientName} onChange={(event) => setClientName(event.target.value)} />
        <SelectField
          label="Tipo Documento"
          value={userDocumentType}
          onChange={(event) => setUserDocumentType(Number(event.target.value))}
          options={DOCUMENT_TYPES}
        />
        <TextField
          label="Número de identificación"
          value={documentNumber}
          onChange={(event) => setDocumentNumber(event.target.value)}
          error={docError}
        />

        <div className="field">
          <Label mandatory={false}>Fotos de la actividad</Label>
          <FotoRapida token={token} onChange={setUploadIds} />
        </div>

        {error && <p className="field-error">{error}</p>}

        <div className="action-zone">
          <button type="submit" className="btn-primary" disabled={!canSubmit || loading}>
            <i className="fi fi-rr-check" aria-hidden="true" />
            {loading ? 'Guardando…' : 'Guardar'}
          </button>
        </div>
      </form>
    </>
  )
}

