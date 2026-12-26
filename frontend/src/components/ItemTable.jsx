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
    case 'last_price': return item.last_price ?? -Infinity
    case 'ai_price': return item.ai_price ?? -Infinity
    case 'profit_pct': return item.profit_pct ?? -Infinity
    case 'pure_profit_pct': return item.pure_profit_pct ?? -Infinity
    case 'pure_net_proceeds': return item.pure_net_proceeds ?? -Infinity
    case 'spot_value_usd': return item.spot_value_usd ?? -Infinity
    case 'premium_pct': return item.premium_pct ?? Infinity
    case 'ai_premium_pct': return item.ai_premium_pct ?? Infinity
    case 'in_stock': return item.in_stock ? 0 : 1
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

// Higher is better for these, so they sort best-first on the first click.
const DESC_FIRST = new Set(['pure_profit_pct', 'profit_pct', 'pure_net_proceeds'])

/* How good a resale deal is, judged against the Min Resale % alert setting
   (or break-even if none is set). */
function dealColor(pct, threshold) {
  if (pct == null) return '#475569'
  const line = threshold ?? 0
  if (pct >= line) return '#4ade80'
  if (pct >= line - 1) return '#facc15'
  return '#f87171'
}

function SortIndicator({ active, dir }) {
  if (!active) return <span style={{ opacity: 0.2, marginLeft: '4px' }}>↕</span>
  return <span style={{ marginLeft: '4px', color: '#93c5fd' }}>{dir === 'asc' ? '↑' : '↓'}</span>
}

function costcoUrl(item) {
  return `https://www.costco.com/.product.${item.part_number}.html`
}

function ResalePct({ pct, usd, threshold, big = true }) {
  if (pct == null) return <span style={{ color: '#334155' }}>—</span>
  const color = dealColor(pct, threshold)
  return (
    <div>
      <div style={{ color, fontWeight: 700, fontSize: big ? '16px' : '13px', lineHeight: 1.2 }}>{fmtPct(pct)}</div>
      {usd != null && <div style={{ color: '#64748b', fontSize: '11px' }}>{usd >= 0 ? '+' : ''}{fmt(usd)}</div>}
    </div>
  )
}

function DealCard({ item, threshold }) {
  const good = item.in_stock && item.pure_profit_pct != null && item.pure_profit_pct >= (threshold ?? 0)
  return (
    <a href={costcoUrl(item)} target="_blank" rel="noopener noreferrer" style={{
      display: 'block', textDecoration: 'none', color: 'inherit',
      padding: '12px', borderRadius: '10px', marginBottom: '8px',
      background: item.in_stock ? 'rgba(30,41,59,0.55)' : 'rgba(15,23,42,0.6)',
      border: `1px solid ${good ? 'rgba(74,222,128,0.5)' : '#1e293b'}`,
      opacity: item.in_stock ? 1 : 0.7,
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '12px', alignItems: 'flex-start' }}>
        <div style={{ minWidth: 0 }}>
          <div style={{ color: '#e2e8f0', fontSize: '14px', fontWeight: 500, lineHeight: 1.3 }}>{item.product_name}</div>
          <div style={{ display: 'flex', gap: '6px', alignItems: 'center', marginTop: '6px', flexWrap: 'wrap' }}>
            <MetalBadge metal={item.metal} itemType={item.item_type} />
            <StockBadge inStock={item.in_stock} lastInStock={item.last_in_stock} />
          </div>
        </div>
        <div style={{ textAlign: 'right', flexShrink: 0 }}>
          <ResalePct pct={item.pure_profit_pct} usd={item.pure_profit_usd} threshold={threshold} />
          <div style={{ color: '#475569', fontSize: '10px', marginTop: '2px' }}>vs Pure</div>
        </div>
      </div>
      <div style={{ display: 'flex', gap: '16px', marginTop: '10px', fontSize: '12px', color: '#94a3b8' }}>
        <span><span style={{ color: '#64748b' }}>Costco </span>{fmt(item.last_price)}</span>
        <span><span style={{ color: '#64748b' }}>Pure net </span>{fmt(item.pure_net_proceeds)}</span>
        <span style={{ color: premiumColor(item.premium_pct) }}><span style={{ color: '#64748b' }}>Prem </span>{fmtPct(item.premium_pct)}</span>
      </div>
    </a>
  )
}

export default function ItemTable({ items, threshold = null, isMobile = false }) {
  const [sortCol, setSortCol] = useState('pure_profit_pct')
  const [sortDir, setSortDir] = useState('desc')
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
      setSortDir(DESC_FIRST.has(col) ? 'desc' : 'asc')
    }
  }

  // In stock first, then by the chosen column.
  const sorted = sortItems(items, sortCol, sortDir).sort((a, b) => (b.in_stock ? 1 : 0) - (a.in_stock ? 1 : 0))
  const hasDealer = items.some(i => i.ai_price != null)
  const lineNote = threshold != null
    ? `Green = beats your ${fmtPct(threshold)} Min Resale %; yellow = within 1% of it.`
    : 'Green = at or above break-even. Set Min Resale % in your alerts to change the line.'

  if (isMobile) {
    return (
      <div>
        <div style={{ color: '#475569', fontSize: '11px', marginBottom: '8px' }}>{lineNote} Tap a card to open it on Costco.</div>
        {sorted.map(item => <DealCard key={item.id} item={item} threshold={threshold} />)}
      </div>
    )
  }

  function th(label, col, extra = {}) {
    const active = sortCol === col
    return (
      <th style={{ ...COL.th, ...extra, color: active ? '#93c5fd' : '#64748b' }} onClick={() => handleSort(col)}>
        {label}<SortIndicator active={active} dir={sortDir} />
      </th>
    )
  }

  return (
    <div style={{ overflowX: 'auto' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px', gap: '12px' }}>
        <span style={{ color: '#475569', fontSize: '11px' }}>{lineNote}</span>
        <button
          onClick={() => setShowExtra(x => !x)}
          style={{
            background: 'none', border: '1px solid #1e293b', borderRadius: '5px',
            color: showExtra ? '#93c5fd' : '#475569', cursor: 'pointer',
            padding: '2px 8px', fontSize: '11px', flexShrink: 0,
          }}
        >
          {showExtra ? 'Fewer columns' : 'More columns'}
        </button>
      </div>
      <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: '820px' }}>
        <thead>
          <tr style={{ background: '#0f172a' }}>
            {th('Product', 'product_name')}
            {th('Costco', 'last_price', { textAlign: 'right' })}
            {th('Resale vs Pure', 'pure_profit_pct', { textAlign: 'right' })}
            {th('Pure Net', 'pure_net_proceeds', { textAlign: 'right' })}
            {hasDealer && th('Dealer', 'ai_price', { textAlign: 'right' })}
            {hasDealer && th('vs Dealer', 'profit_pct', { textAlign: 'right' })}
            {showExtra && th('Spot Value', 'spot_value_usd', { textAlign: 'right' })}
            {th('Premium', 'premium_pct')}
            {showExtra && hasDealer && th('Dealer Prem', 'ai_premium_pct')}
            {th('Stock', 'in_stock')}
          </tr>
        </thead>
        <tbody>
          {sorted.map(item => {
            const good = item.in_stock && item.pure_profit_pct != null && item.pure_profit_pct >= (threshold ?? 0)
            return (
              <tr key={item.id} style={{
                background: item.in_stock ? 'rgba(30,41,59,0.4)' : 'transparent',
                opacity: item.in_stock ? 1 : 0.6,
                boxShadow: good ? 'inset 3px 0 0 #4ade80' : 'none',
              }}>
                <td style={{ ...COL.td, maxWidth: '340px' }}>
                  <a href={costcoUrl(item)} target="_blank" rel="noopener noreferrer"
                    style={{ color: '#93c5fd', textDecoration: 'none', fontSize: '13px', lineHeight: 1.3 }}>
                    {item.product_name}
                  </a>
                  <div style={{ display: 'flex', gap: '6px', alignItems: 'center', marginTop: '4px' }}>
                    <MetalBadge metal={item.metal} itemType={item.item_type} />
                    {item.weight_oz && <span style={{ color: '#475569', fontSize: '11px' }}>{fmtOz(item.weight_oz)}</span>}
                  </div>
                </td>
                <td style={{ ...COL.td, textAlign: 'right', color: '#e2e8f0', fontWeight: 500 }}>{fmt(item.last_price)}</td>
                <td style={{ ...COL.td, textAlign: 'right' }}>
                  <ResalePct pct={item.pure_profit_pct} usd={item.pure_profit_usd} threshold={threshold} />
                </td>
                <td style={{ ...COL.td, textAlign: 'right' }}>
                  {item.pure_net_proceeds != null ? (
                    <a href={item.pure_url} target="_blank" rel="noopener noreferrer"
                      style={{ color: '#94a3b8', textDecoration: 'none' }}>{fmt(item.pure_net_proceeds)}</a>
                  ) : <span style={{ color: '#334155' }}>—</span>}
                  {item.pure_bid != null && <div style={{ color: '#334155', fontSize: '10px' }}>bid {fmt(item.pure_bid)}</div>}
                </td>
                {hasDealer && (
                  <td style={{ ...COL.td, textAlign: 'right' }}>
                    {item.ai_price ? (
                      <span style={{ color: item.ai_current_status === 'stale' ? '#475569' : '#94a3b8' }}>{fmt(item.ai_price)}</span>
                    ) : <span style={{ color: '#334155' }}>—</span>}
                    {item.ai_last_seen && (
                      <div style={{ ...aiAgeStyle(item.ai_last_seen), fontSize: '10px' }}>
                        {item.ai_current_status === 'stale' ? '⚠ ' : ''}{fmtDate(item.ai_last_seen)}
                      </div>
                    )}
                  </td>
                )}
                {hasDealer && (
                  <td style={{ ...COL.td, textAlign: 'right' }}>
                    <ResalePct pct={item.profit_pct} usd={item.profit_usd} threshold={threshold} big={false} />
                  </td>
                )}
                {showExtra && <td style={{ ...COL.td, textAlign: 'right', color: '#94a3b8' }}>{fmt(item.spot_value_usd)}</td>}
                <PremiumCell pct={item.premium_pct} usd={item.premium_usd} />
                {showExtra && hasDealer && <PremiumCell pct={item.ai_premium_pct} usd={item.ai_premium_usd} />}
                <td style={COL.td}><StockBadge inStock={item.in_stock} lastInStock={item.last_in_stock} /></td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
