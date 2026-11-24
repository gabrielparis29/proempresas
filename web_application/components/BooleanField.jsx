import Label from './Label.jsx'

// Matches Figma's Boolean/BooleanItem (SI/NO pill pair) -- used for ¿Posee propiedad raíz?.
export default function BooleanField({ label, mandatory = true, value, onChange }) {
  return (
    <div className="field">
      <Label mandatory={mandatory}>{label}</Label>
      <div className="boolean-field">
        <button
          type="button"
          className={`boolean-item${value === true ? ' boolean-item-selected' : ''}`}
          onClick={() => onChange(true)}
        >
          SI
        </button>
        <button
          type="button"
          className={`boolean-item${value === false ? ' boolean-item-selected' : ''}`}
          onClick={() => onChange(false)}
        >
          NO
        </button>
      </div>
    </div>
  )
}