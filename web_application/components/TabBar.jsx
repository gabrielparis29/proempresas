import useArrowKeyTabs from './useArrowKeyTabs.js'

export default function TabBar({ tabs, active, onChange }) {
  useArrowKeyTabs(tabs.map((tab) => tab.key), active, onChange)

  return (
    <div className="tab-bar">
      {tabs.map((tab) => {
        const isActive = tab.key === active
        return (
          <button
            key={tab.key}
            type="button"
            className={`tab-bar-item${isActive ? ' tab-bar-item-active' : ''}`}
            onClick={() => onChange(tab.key)}
          >
            {isActive && <i className={`fi ${tab.icon}`} aria-hidden="true" />}
            {tab.label}
          </button>
        )
      })}
    </div>
  )
}
