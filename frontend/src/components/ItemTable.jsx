import { useState } from 'react'

const COL = {
  th: {
    padding: '8px 12px',
    textAlign: 'left',
    fontSize: '11px',
    textTransform: 'uppercase',
    letterSpacing: '0.05em',
    color: '#64748b',
    borderBottom: '1px solid #1e293b',
    whiteSpace: 'nowrap',
    cursor: 'pointer',
    userSelect: 'none',
  },
  td: {
    padding: '10px 12px',
    fontSize: '13px',
    borderBottom: '1px solid #0f172a',
    verticalAlign: 'middle',
  },
}

function premiumColor(pct) {
  if (pct == null) return '#64748b'
  if (pct < 0) return '#22c55e'
  if (pct <= 3) return '#4ade80'
  if (pct <= 7) return '#facc15'
  if (pct <= 12) return '#fb923c'
  return '#f87171'
}

function premiumBg(pct) {
  if (pct == null) return 'transparent'
  if (pct < 0) return 'rgba(34,197,94,0.1)'
  if (pct <= 3) return 'rgba(74,222,128,0.07)'
  if (pct <= 7) return 'rgba(250,204,21,0.07)'
  if (pct <= 12) return 'rgba(251,146,60,0.07)'
  return 'rgba(248,113,113,0.07)'
}

function fmt(v, decimals = 2) {
  if (v == null) return '—'
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: decimals }).format(v)
}

function fmtPct(v) {
  if (v == null) return '—'
  const sign = v >= 0 ? '+' : ''
  return `${sign}${v.toFixed(1)}%`
}

function fmtOz(oz) {
  if (oz == null) return ''
  if (oz >= 1) return `${parseFloat(oz.toFixed(3))} oz`
  if (oz >= 0.1) return `${parseFloat(oz.toFixed(4))} oz`
  const g = oz * 31.1035
  return `${parseFloat(g.toFixed(1))}g (${parseFloat(oz.toFixed(4))} oz)`
}

function fmtDate(s) {
  if (!s) return '—'
  const d = new Date(s + (s.endsWith('Z') ? '' : 'Z'))
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

function MetalBadge({ metal, itemType }) {
  const colors = { gold: '#a16207', silver: '#475569', platinum: '#312e81' }
  const bg = colors[metal] || '#1e293b'
  return (
    <span style={{
      display: 'inline-flex', gap: '4px', alignItems: 'center',
      padding: '2px 8px', borderRadius: '999px',
      background: bg, color: '#e2e8f0', fontSize: '11px', fontWeight: 600,
    }}>
      {metal} {itemType && <span style={{ opacity: 0.7 }}>· {itemType}</span>}
    </span>
  )
}

function PremiumCell({ pct, usd }) {
  const color = premiumColor(pct)
  const bg = premiumBg(pct)
  return (
    <td style={{ ...COL.td, background: bg }}>
      <div style={{ color, fontWeight: 600 }}>{fmtPct(pct)}</div>
      {usd != null && <div style={{ color: '#475569', fontSize: '11px' }}>{fmt(usd)}</div>}
      {pct < 0 && <div style={{ color: '#22c55e', fontSize: '10px', fontWeight: 700 }}>BELOW SPOT</div>}
    </td>
  )
}

function StockBadge({ inStock, lastInStock }) {
  if (inStock) {
    return (
      <span style={{
        padding: '2px 8px', borderRadius: '999px',
        background: 'rgba(34,197,94,0.15)', color: '#4ade80',
        fontSize: '11px', fontWeight: 700,
      }}>IN STOCK</span>
    )
  }
  return (
    <span style={{ color: '#475569', fontSize: '11px' }}>
      {lastInStock ? fmtDate(lastInStock) : 'Never'}
    </span>
  )
}

function aiAgeStyle(lastSeen) {
  if (!lastSeen) return { color: '#334155' }
  const hours = (Date.now() - new Date(lastSeen + (lastSeen.endsWith('Z') ? '' : 'Z')).getTime()) / 3_600_000
  if (hours > 72) return { color: '#f87171' }
  if (hours > 24) return { color: '#fb923c' }
  return { color: '#334155' }
}

function getValue(item, col) {
  switch (col) {
    case 'product_name': return item.product_name?.toLowerCase() ?? ''
    case 'metal': return (item.metal ?? '') + (item.item_type ?? '')
    case 'last_price': return item.last_price ?? -Infinity
    case 'ai_price': return item.ai_price ?? -Infinity
    case 'profit_usd': return item.profit_usd ?? -Infinity
    case 'pure_profit_usd': return item.pure_profit_usd ?? -Infinity
    case 'spot_value_usd': return item.spot_value_usd ?? -Infinity
    case 'premium_pct': return item.premium_pct ?? Infinity
    case 'ai_premium_pct': return item.ai_premium_pct ?? Infinity
    case 'in_stock': return item.in_stock ? 0 : 1
    case 'last_checked': return item.last_checked ?? ''
    default: return ''
  }
}

function sortItems(items, col, dir) {
  return [...items].sort((a, b) => {
    const av = getValue(a, col)
    const bv = getValue(b, col)
    if (av < bv) return dir === 'asc' ? -1 : 1
    if (av > bv) return dir === 'asc' ? 1 : -1
    return 0
  })
}

function SortIndicator({ active, dir }) {
  if (!active) return <span style={{ opacity: 0.2, marginLeft: '4px' }}>↕</span>
  return <span style={{ marginLeft: '4px', color: '#93c5fd' }}>{dir === 'asc' ? '↑' : '↓'}</span>
}

export default function ItemTable({ items }) {
  const [sortCol, setSortCol] = useState('in_stock')
  const [sortDir, setSortDir] = useState('asc')
  const [showExtra, setShowExtra] = useState(false)

  if (!items.length) {
    return (
      <div style={{ textAlign: 'center', padding: '60px 0', color: '#475569' }}>
        No items match your filters.
      </div>
    )
  }

  function handleSort(col) {
    if (sortCol === col) {
      setSortDir(d => d === 'asc' ? 'desc' : 'asc')
    } else {
      setSortCol(col)
      setSortDir('asc')
    }
  }

  function th(label, col, extra = {}) {
    const active = sortCol === col
    return (
      <th
        style={{ ...COL.th, ...extra, color: active ? '#93c5fd' : '#64748b' }}
        onClick={() => handleSort(col)}
      >
        {label}<SortIndicator active={active} dir={sortDir} />
      </th>
    )
  }

  const sorted = sortItems(items, sortCol, sortDir)

  return (
    <div style={{ overflowX: 'auto' }}>
      <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '4px' }}>
        <button
          onClick={() => setShowExtra(x => !x)}
          style={{
            background: 'none', border: '1px solid #1e293b', borderRadius: '5px',
            color: showExtra ? '#93c5fd' : '#475569', cursor: 'pointer',
            padding: '2px 8px', fontSize: '11px',
          }}
        >
          {showExtra ? 'Fewer columns' : 'More columns'}
        </button>
      </div>
      <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: showExtra ? '1350px' : '1050px' }}>
        <thead>
          <tr style={{ background: '#0f172a' }}>
            {th('Product', 'product_name')}
            {th('Metal/Type', 'metal')}
            {th('Costco Price', 'last_price', { textAlign: 'right' })}
            {th('AI Price', 'ai_price', { textAlign: 'right' })}
            {th('AI P/L', 'profit_usd', { textAlign: 'right' })}
            {th('Pure Net', 'pure_profit_usd', { textAlign: 'right' })}
            {th('Pure P/L', 'pure_profit_usd', { textAlign: 'right' })}
            {showExtra && th('Spot Value', 'spot_value_usd', { textAlign: 'right' })}
            {th('Costco Prem', 'premium_pct')}
            {showExtra && th('AI Prem', 'ai_premium_pct')}
            {th('Stock', 'in_stock')}
            {th('Last Checked', 'last_checked', { whiteSpace: 'nowrap', minWidth: '130px' })}
          </tr>
        </thead>
        <tbody>
          {sorted.map(item => (
            <tr key={item.id} style={{ background: item.in_stock ? 'rgba(30,41,59,0.4)' : 'transparent' }}>
              <td style={{ ...COL.td, maxWidth: '280px' }}>
                <a
                  href={`https://www.costco.com/.product.${item.part_number}.html`}
                  target="_blank"
                  rel="noopener noreferrer"
                  style={{ color: '#93c5fd', textDecoration: 'none', fontSize: '13px', lineHeight: 1.3 }}
                >
                  {item.product_name}
                </a>
                {item.weight_oz && (
                  <div style={{ color: '#475569', fontSize: '11px', marginTop: '2px' }}>
                    {fmtOz(item.weight_oz)}
                  </div>
                )}
              </td>
              <td style={COL.td}>
                <MetalBadge metal={item.metal} itemType={item.item_type} />
              </td>
              <td style={{ ...COL.td, textAlign: 'right', color: '#e2e8f0', fontWeight: 500 }}>
                {fmt(item.last_price)}
              </td>
              <td style={{ ...COL.td, textAlign: 'right' }}>
                {item.ai_price ? (
                  <span style={{ color: item.ai_current_status === 'stale' ? '#475569' : '#a5f3fc' }}>
                    {fmt(item.ai_price)}
                  </span>
                ) : (
                  <span style={{ color: '#334155' }}>—</span>
                )}
                {item.ai_last_seen && (
                  <div style={{ ...aiAgeStyle(item.ai_last_seen), fontSize: '10px' }}>
                    {item.ai_current_status === 'stale' ? '⚠ ' : ''}{fmtDate(item.ai_last_seen)}
                  </div>
                )}
              </td>
              <td style={{ ...COL.td, textAlign: 'right' }}>
                {item.profit_usd != null ? (
                  <div>
                    <span style={{ color: item.profit_usd >= 0 ? '#4ade80' : '#f87171', fontWeight: 600 }}>
                      {item.profit_usd >= 0 ? '+' : ''}{fmt(item.profit_usd)}
                    </span>
                    <div style={{ color: item.profit_pct >= 0 ? '#4ade80' : '#f87171', fontSize: '11px' }}>
                      {fmtPct(item.profit_pct)}
                    </div>
                  </div>
                ) : (
                  <span style={{ color: '#334155' }}>—</span>
                )}
              </td>
              <td style={{ ...COL.td, textAlign: 'right' }}>
                {item.pure_net_proceeds != null ? (
                  <a
                    href={item.pure_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    style={{ color: '#67e8f9', textDecoration: 'none', fontWeight: 500 }}
                  >
                    {fmt(item.pure_net_proceeds)}
                  </a>
                ) : (
                  <span style={{ color: '#334155' }}>—</span>
                )}
                {item.pure_bid != null && (
                  <div style={{ color: '#334155', fontSize: '10px' }}>bid {fmt(item.pure_bid)}</div>
                )}
              </td>
              <td style={{ ...COL.td, textAlign: 'right' }}>
                {item.pure_profit_usd != null ? (
                  <div>
                    <span style={{ color: item.pure_profit_usd >= 0 ? '#4ade80' : '#f87171', fontWeight: 600 }}>
                      {item.pure_profit_usd >= 0 ? '+' : ''}{fmt(item.pure_profit_usd)}
                    </span>
                    <div style={{ color: item.pure_profit_pct >= 0 ? '#4ade80' : '#f87171', fontSize: '11px' }}>
                      {fmtPct(item.pure_profit_pct)}
                    </div>
                  </div>
                ) : (
                  <span style={{ color: '#334155' }}>—</span>
                )}
              </td>
              {showExtra && (
                <td style={{ ...COL.td, textAlign: 'right', color: '#94a3b8' }}>
                  {fmt(item.spot_value_usd)}
                </td>
              )}
              <PremiumCell pct={item.premium_pct} usd={item.premium_usd} />
              {showExtra && <PremiumCell pct={item.ai_premium_pct} usd={item.ai_premium_usd} />}
              <td style={COL.td}>
                <StockBadge inStock={item.in_stock} lastInStock={item.last_in_stock} />
              </td>
              <td style={{ ...COL.td, color: '#475569', fontSize: '11px', whiteSpace: 'nowrap' }}>
                {fmtDate(item.last_checked)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
