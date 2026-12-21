const styles = {
  bar: {
    display: 'flex',
    flexWrap: 'wrap',
    gap: '12px',
    alignItems: 'center',
    padding: '12px 0',
    borderBottom: '1px solid #1e293b',
    marginBottom: '8px',
  },
  group: { display: 'flex', flexDirection: 'column', gap: '3px' },
  label: { fontSize: '10px', textTransform: 'uppercase', letterSpacing: '0.05em', color: '#64748b' },
  toggle: {
    padding: '5px 12px',
    borderRadius: '6px',
    border: '1px solid #334155',
    background: '#1e293b',
    color: '#94a3b8',
    cursor: 'pointer',
    fontSize: '13px',
    transition: 'all 0.15s',
  },
  toggleActive: {
    background: '#1d4ed8',
    borderColor: '#3b82f6',
    color: '#fff',
  },
  input: {
    padding: '5px 8px',
    borderRadius: '6px',
    border: '1px solid #334155',
    background: '#1e293b',
    color: '#e2e8f0',
    fontSize: '13px',
    width: '90px',
  },
  select: {
    padding: '5px 8px',
    borderRadius: '6px',
    border: '1px solid #334155',
    background: '#1e293b',
    color: '#e2e8f0',
    fontSize: '13px',
  },
  separator: { width: '1px', height: '28px', background: '#1e293b', margin: '0 4px' },
}

const METALS = ['gold', 'silver', 'platinum']
const TYPES = ['bar', 'coin', 'round']
const SORT_OPTIONS = [
  { value: 'premium_pct', label: 'Costco Premium %' },
  { value: 'profit_usd', label: 'AI Profit $' },
  { value: 'pure_profit_usd', label: 'Pure Profit $' },
  { value: 'ai_premium_pct', label: 'AI Premium %' },
  { value: 'price', label: 'Price' },
  { value: 'last_in_stock', label: 'Last In Stock' },
]

function Toggle({ active, onClick, children }) {
  return (
    <button
      style={{ ...styles.toggle, ...(active ? styles.toggleActive : {}) }}
      onClick={onClick}
    >
      {children}
    </button>
  )
}

function MultiToggle({ label, options, value, onChange }) {
  const toggle = (opt) => {
    if (value.includes(opt)) {
      if (value.length > 1) onChange(value.filter(v => v !== opt))
    } else {
      onChange([...value, opt])
    }
  }
  const all = value.length === options.length

  return (
    <div style={styles.group}>
      <span style={styles.label}>{label}</span>
      <div style={{ display: 'flex', gap: '4px' }}>
        <Toggle active={all} onClick={() => all ? onChange([options[0]]) : onChange([...options])}>All</Toggle>
        {options.map(opt => (
          <Toggle key={opt} active={value.includes(opt)} onClick={() => toggle(opt)}>
            {opt.charAt(0).toUpperCase() + opt.slice(1)}
          </Toggle>
        ))}
      </div>
    </div>
  )
}

export default function FilterBar({ filters, onChange }) {
  const set = (key, val) => onChange({ ...filters, [key]: val })

  return (
    <div style={styles.bar}>
      <div style={styles.group}>
        <span style={styles.label}>Stock</span>
        <Toggle active={filters.inStockOnly} onClick={() => set('inStockOnly', !filters.inStockOnly)}>
          In Stock Only
        </Toggle>
      </div>

      <div style={styles.group}>
        <span style={styles.label}>Offer</span>
        <Toggle active={filters.hasAiPrice} onClick={() => set('hasAiPrice', !filters.hasAiPrice)}>
          Has Offer
        </Toggle>
      </div>

      <div style={styles.separator} />

      <MultiToggle label="Metal" options={METALS} value={filters.metals} onChange={v => set('metals', v)} />

      <div style={styles.separator} />

      <MultiToggle label="Type" options={TYPES} value={filters.itemTypes} onChange={v => set('itemTypes', v)} />

      <div style={styles.separator} />

      <div style={styles.group}>
        <span style={styles.label}>Max Costco Premium %</span>
        <input
          style={styles.input}
          type="number"
          placeholder="Any"
          value={filters.maxPremiumPct ?? ''}
          onChange={e => set('maxPremiumPct', e.target.value ? Number(e.target.value) : null)}
        />
      </div>

      <div style={styles.group}>
        <span style={styles.label}>Min Pure P/L %</span>
        <input
          style={styles.input}
          type="number"
          placeholder="Any"
          value={filters.minPureProfitPct ?? ''}
          onChange={e => set('minPureProfitPct', e.target.value ? Number(e.target.value) : null)}
        />
      </div>

      <div style={styles.group}>
        <span style={styles.label}>Price Range</span>
        <div style={{ display: 'flex', gap: '4px', alignItems: 'center' }}>
          <input
            style={styles.input}
            type="number"
            placeholder="Min $"
            value={filters.minPrice ?? ''}
            onChange={e => set('minPrice', e.target.value ? Number(e.target.value) : null)}
          />
          <span style={{ color: '#475569' }}>–</span>
          <input
            style={styles.input}
            type="number"
            placeholder="Max $"
            value={filters.maxPrice ?? ''}
            onChange={e => set('maxPrice', e.target.value ? Number(e.target.value) : null)}
          />
        </div>
      </div>

      <div style={styles.separator} />

      <div style={styles.group}>
        <span style={styles.label}>Sort By</span>
        <select
          style={styles.select}
          value={filters.sortBy}
          onChange={e => set('sortBy', e.target.value)}
        >
          {SORT_OPTIONS.map(o => (
            <option key={o.value} value={o.value}>{o.label}</option>
          ))}
        </select>
      </div>
    </div>
  )
}
