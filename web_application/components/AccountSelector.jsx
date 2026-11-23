import { useState } from 'react'

// Closed: shows the selected account. Open: shows it again (now with a down caret) plus
// every other option below it, each clickable to switch and close.
export default function AccountSelector({ options, value, onChange }) {
  const [open, setOpen] = useState(false)
  const selected = options.find((option) => option.user_id === value) ?? options[0]
  const others = options.filter((option) => option.user_id !== selected?.user_id)

  if (!selected) return null

  return (
    <div className="account-selector">
      <button type="button" className="account-selector-row" onClick={() => setOpen((isOpen) => !isOpen)}>
        <span className="account-selector-info">
          <span className="text-heading account-selector-name">{selected.name}</span>
          <span className="text-body-small account-selector-role">{selected.tier.description}</span>
        </span>
        <i className={`fi ${open ? 'fi-rr-caret-down' : 'fi-rr-caret-right'}`} aria-hidden="true" />
      </button>
      {open && others.length > 0 && (
        <>
          <div className="account-selector-divider" />
          {others.map((option) => (
            <button
              key={option.user_id}
              type="button"
              className="account-selector-row"
              onClick={() => {
                onChange(option.user_id)
                setOpen(false)
              }}
            >
              <span className="account-selector-info">
                <span className="text-heading account-selector-name">{option.name}</span>
                <span className="text-body-small account-selector-role">{option.tier.description}</span>
              </span>
            </button>
          ))}
        </>
      )}
    </div>
  )
}