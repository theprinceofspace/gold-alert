import { useState, useEffect, useCallback, useRef } from 'react'
import SpotPriceBadge from './components/SpotPriceBadge.jsx'
import FilterBar from './components/FilterBar.jsx'
import ItemTable from './components/ItemTable.jsx'
import AlertConfig from './components/AlertConfig.jsx'
import SpotChart from './components/SpotChart.jsx'
import Settings from './components/Settings.jsx'

const styles = {
  app: { minHeight: '100vh', background: '#0f1117', color: '#e2e8f0' },
  header: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: '14px 24px',
    background: '#0c0f18',
    borderBottom: '1px solid #1e293b',
    flexWrap: 'wrap',
    gap: '12px',
  },
  headerLeft: { display: 'flex', alignItems: 'center', gap: '24px' },
  title: { fontSize: '20px', fontWeight: 700, color: '#f8fafc', letterSpacing: '-0.01em' },
  headerRight: { display: 'flex', alignItems: 'center', gap: '16px' },
  statusDot: (status) => ({
    display: 'inline-flex', alignItems: 'center', gap: '5px', fontSize: '11px', color: '#64748b',
  }),
  dot: (status) => {
    const colors = { ok: '#22c55e', error: '#ef4444', starting: '#facc15', connecting: '#facc15', reconnecting: '#facc15', not_connected: '#475569', disabled: '#475569', unknown: '#475569' }
    return { width: '7px', height: '7px', borderRadius: '50%', background: colors[status] || '#475569' }
  },
  main: (isMobile) => ({ display: 'flex', gap: '0', height: isMobile ? 'auto' : 'calc(100vh - 57px)', flexDirection: isMobile ? 'column' : 'row' }),
  content: (isMobile) => ({ flex: 1, overflowY: isMobile ? 'visible' : 'auto', padding: isMobile ? '12px 16px' : '16px 24px' }),
  sidebar: (isMobile) => ({
    width: isMobile ? '100%' : '340px',
    borderLeft: isMobile ? 'none' : '1px solid #1e293b',
    borderTop: isMobile ? '1px solid #1e293b' : 'none',
    overflowY: isMobile ? 'visible' : 'auto',
    padding: '16px',
    flexShrink: 0,
  }),
  tabs: { display: 'flex', gap: '0', borderBottom: '1px solid #1e293b', marginBottom: '16px', overflowX: 'auto' },
  tab: (active) => ({
    padding: '8px 16px',
    fontSize: '13px',
    cursor: 'pointer',
    color: active ? '#93c5fd' : '#64748b',
    background: 'none',
    border: 'none',
    borderBottom: active ? '2px solid #3b82f6' : '2px solid transparent',
    transition: 'color 0.15s',
    whiteSpace: 'nowrap',
  }),
  itemCount: { fontSize: '12px', color: '#64748b', marginBottom: '8px' },
  tgMsg: {
    padding: '10px 12px',
    borderRadius: '6px',
    background: '#1e293b',
    marginBottom: '8px',
    fontSize: '12px',
    lineHeight: 1.5,
  },
  tgParsed: { color: '#4ade80', fontSize: '10px', fontWeight: 600, marginBottom: '4px' },
  tgUnparsed: { color: '#475569', fontSize: '10px', marginBottom: '4px' },
  tgTime: { color: '#334155', fontSize: '10px', marginTop: '4px' },
  histRow: {
    padding: '10px 0',
    borderBottom: '1px solid #1e293b',
    fontSize: '12px',
    display: 'grid',
    gridTemplateColumns: '1fr auto',
    gap: '4px',
  },
}

const STATUS_TEXT = {
  ok: 'Working', error: 'Error', starting: 'Starting', connecting: 'Connecting',
  reconnecting: 'Reconnecting', not_connected: 'Not logged in', disabled: 'Off', unknown: 'Unknown',
}

function StatusDot({ label, status }) {
  return (
    <span style={styles.statusDot()} title={`${label}: ${STATUS_TEXT[status] || status}`}>
      <span style={styles.dot(status)} />
      {label}
    </span>
  )
}

function fmtDate(s) {
  if (!s) return '—'
  const d = new Date(s + (s.endsWith('Z') ? '' : 'Z'))
  return d.toLocaleString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

function fmt(v) {
  if (!v) return '—'
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(v)
}

const DEFAULT_FILTERS = {
  inStockOnly: true,
  hasAiPrice: false,
  metals: ['gold', 'silver', 'platinum'],
  itemTypes: ['bar', 'coin', 'round'],
  maxPremiumPct: null,
  minPureProfitPct: null,
  minPrice: null,
  maxPrice: null,
  sortBy: 'pure_profit_usd',
}

const FILTERS_KEY = 'goldAlertFilters'

function loadFilters() {
  try {
    const saved = localStorage.getItem(FILTERS_KEY)
    if (saved) return { ...DEFAULT_FILTERS, ...JSON.parse(saved) }
  } catch {}
  return DEFAULT_FILTERS
}

function saveFilters(f) {
  try { localStorage.setItem(FILTERS_KEY, JSON.stringify(f)) } catch {}
}

export default function App() {
  const [tab, setTab] = useState('items')
  const [filters, setFilters] = useState(loadFilters)
  const [data, setData] = useState({ spot: null, items: [] })
  const [loading, setLoading] = useState(true)
  const [status, setStatus] = useState(null)
  const [tgMessages, setTgMessages] = useState([])
  const [alertHistory, setAlertHistory] = useState([])
  const [historyOffset, setHistoryOffset] = useState(0)
  const [hasMoreHistory, setHasMoreHistory] = useState(false)
  const [lastUpdated, setLastUpdated] = useState(null)
  const [isMobile, setIsMobile] = useState(window.innerWidth < 768)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [setup, setSetup] = useState(null)
  const filtersRef = useRef(filters)

  const buildQuery = useCallback((f) => {
    const p = new URLSearchParams()
    if (f.inStockOnly) p.set('in_stock', 'true')
    if (f.hasAiPrice) p.set('has_ai_price', 'true')
    if (f.maxPremiumPct != null) p.set('max_premium_pct', f.maxPremiumPct)
    if (f.minPrice != null) p.set('min_price', f.minPrice)
    if (f.maxPrice != null) p.set('max_price', f.maxPrice)
    if (f.sortBy) p.set('sort_by', f.sortBy)
    return p.toString()
  }, [])

  const loadItems = useCallback(async (f) => {
    try {
      const q = buildQuery(f || filters)
      const r = await fetch(`/api/items?${q}`)
      if (r.ok) {
        const d = await r.json()
        // Client-side metal/type filter (server filters too but let's keep UI snappy)
        let items = d.items
        if (f?.metals && f.metals.length < 3) {
          items = items.filter(i => f.metals.includes(i.metal))
        }
        if (f?.itemTypes && f.itemTypes.length < 3) {
          items = items.filter(i => f.itemTypes.includes(i.item_type))
        }
        if (f?.minPureProfitPct != null) {
          items = items.filter(i => i.pure_profit_pct != null && i.pure_profit_pct >= f.minPureProfitPct)
        }
        setData({ spot: d.spot, items })
        setLastUpdated(new Date())
        setLoading(false)
      }
    } catch {}
  }, [buildQuery, filters])

  const [threshold, setThreshold] = useState(null)
  const loadThreshold = async () => {
    try {
      const r = await fetch('/api/users')
      if (!r.ok) return
      const users = await r.json()
      const cfg = users.flatMap(u => u.alert_configs || []).find(c => c.min_profit_pct != null)
      setThreshold(cfg ? cfg.min_profit_pct : null)
    } catch {}
  }

  const loadStatus = async () => {
    try {
      const r = await fetch('/api/status')
      if (r.ok) setStatus(await r.json())
    } catch {}
  }

  const loadSetup = async () => {
    try {
      const r = await fetch('/api/setup/status')
      if (r.ok) setSetup(await r.json())
    } catch {}
  }

  const openAlertsPanel = () => {
    if (isMobile) setTab('alerts')
    else setSidebarOpen(true)
  }

  const loadTgMessages = async () => {
    try {
      const r = await fetch('/api/telegram/messages?limit=30')
      if (r.ok) setTgMessages(await r.json())
    } catch {}
  }

  const PAGE = 50

  const loadAlertHistory = async (reset = true) => {
    const offset = reset ? 0 : historyOffset
    try {
      const r = await fetch(`/api/alerts/history?limit=${PAGE}&offset=${offset}`)
      if (r.ok) {
        const rows = await r.json()
        setAlertHistory(prev => reset ? rows : [...prev, ...rows])
        const newOffset = offset + rows.length
        setHistoryOffset(newOffset)
        setHasMoreHistory(rows.length === PAGE)
      }
    } catch {}
  }

  useEffect(() => { filtersRef.current = filters }, [filters])

  useEffect(() => {
    loadItems(filtersRef.current)
    loadStatus()
    loadThreshold()
    loadSetup()
    const iv = setInterval(() => { loadItems(filtersRef.current); loadStatus(); loadThreshold() }, 30_000)
    return () => clearInterval(iv)
  }, [])

  useEffect(() => {
    const handler = () => setIsMobile(window.innerWidth < 768)
    window.addEventListener('resize', handler)
    return () => window.removeEventListener('resize', handler)
  }, [])

  useEffect(() => {
    if (tab === 'telegram') loadTgMessages()
    if (tab === 'history') loadAlertHistory(true)
  }, [tab])

  const handleFilterChange = (f) => {
    setFilters(f)
    saveFilters(f)
    loadItems(f)
  }

  const inStockCount = data.items.filter(i => i.in_stock).length
  const telegramOn = !['not_connected', 'disabled', undefined].includes(status?.telegram_listener_status)

  return (
    <div style={styles.app}>
      <header style={{ ...styles.header, ...(isMobile ? { padding: '12px 16px', alignItems: 'flex-start', flexDirection: 'column', gap: '8px' } : {}) }}>
        <div style={{ ...styles.headerLeft, ...(isMobile ? { flexDirection: 'column', alignItems: 'flex-start', gap: '6px' } : {}) }}>
          <div style={styles.title}>🥇 Gold Alert</div>
          <SpotPriceBadge />
        </div>
        <div style={styles.headerRight}>
          {lastUpdated && (
            <span style={{ fontSize: '11px', color: '#475569' }}>
              Updated {lastUpdated.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' })}
            </span>
          )}
          <StatusDot label="Costco" status={status?.costco_poller_status || 'unknown'} />
          {telegramOn && <StatusDot label="Telegram" status={status?.telegram_listener_status || 'unknown'} />}
          <StatusDot label="Pure" status={status?.pure_poller_status || 'unknown'} />
          {!isMobile && (
            <button
              onClick={() => setSidebarOpen(o => !o)}
              title={sidebarOpen ? 'Hide alerts panel' : 'Show alerts panel'}
              style={{
                background: 'none', border: '1px solid #1e293b', borderRadius: '6px',
                color: sidebarOpen ? '#93c5fd' : '#475569', cursor: 'pointer',
                padding: '4px 8px', fontSize: '16px', lineHeight: 1, display: 'flex', alignItems: 'center',
              }}
            >
              ☰
            </button>
          )}
        </div>
      </header>

      {setup && !setup.pushover.configured && tab !== 'settings' && (
        <div style={{
          margin: '12px 24px 0', padding: '12px 16px', borderRadius: '8px',
          background: 'rgba(59,130,246,0.1)', border: '1px solid rgba(59,130,246,0.3)',
          display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px', flexWrap: 'wrap',
        }}>
          <span style={{ fontSize: '13px', color: '#bfdbfe' }}>
            👋 <b>Welcome!</b> Prices are loading now. To get alerts on your phone, finish setup (about 2 minutes).
          </span>
          <button
            onClick={() => setTab('settings')}
            style={{ padding: '7px 14px', borderRadius: '6px', border: 'none', background: '#1d4ed8', color: '#fff', cursor: 'pointer', fontSize: '13px', fontWeight: 600 }}
          >
            Finish setup
          </button>
        </div>
      )}

      {tab !== 'settings' && <SpotChart />}

      <div style={styles.main(isMobile)}>
        <div style={styles.content(isMobile)}>
          <div style={styles.tabs}>
            <button style={styles.tab(tab === 'items')} onClick={() => setTab('items')}>
              Items {status ? `(${status.in_stock_count}/${status.item_count})` : ''}
            </button>
            {telegramOn && (
              <button style={styles.tab(tab === 'telegram')} onClick={() => setTab('telegram')}>
                Telegram
              </button>
            )}
            <button style={styles.tab(tab === 'history')} onClick={() => setTab('history')}>
              History
            </button>
            {isMobile && (
              <button style={styles.tab(tab === 'alerts')} onClick={() => setTab('alerts')}>
                Alerts
              </button>
            )}
            <button style={{ ...styles.tab(tab === 'settings'), marginLeft: 'auto' }} onClick={() => setTab('settings')}>
              ⚙ Settings
            </button>
          </div>

          {tab === 'items' && (
            <>
              <FilterBar filters={filters} onChange={handleFilterChange} />
              {loading ? (
                <div style={{ textAlign: 'center', padding: '60px', color: '#475569' }}>Loading…</div>
              ) : (
                <>
                  <div style={styles.itemCount}>
                    {data.items.length} item{data.items.length !== 1 ? 's' : ''} shown
                    {inStockCount > 0 && ` · ${inStockCount} in stock`}
                  </div>
                  <ItemTable items={data.items} threshold={threshold} isMobile={isMobile} />
                </>
              )}
            </>
          )}

          {tab === 'telegram' && (
            <div>
              <div style={{ display: 'flex', gap: '8px', marginBottom: '12px' }}>
                <button
                  onClick={loadTgMessages}
                  style={{ padding: '6px 12px', borderRadius: '6px', border: '1px solid #334155', background: '#1e293b', color: '#94a3b8', cursor: 'pointer', fontSize: '12px' }}
                >
                  Refresh
                </button>
                <button
                  onClick={async () => {
                    try {
                      const r = await fetch('/api/telegram/reparse', { method: 'POST' })
                      if (!r.ok) { alert(`Reparse failed: HTTP ${r.status}`); return }
                      const d = await r.json()
                      alert(`Reparse complete: ${d.newly_parsed} of ${d.total_unmatched} unmatched messages now parsed`)
                      loadTgMessages()
                      loadItems(filtersRef.current)
                    } catch (e) { alert(`Reparse error: ${e.message}`) }
                  }}
                  style={{ padding: '6px 12px', borderRadius: '6px', border: '1px solid #334155', background: '#1e293b', color: '#f59e0b', cursor: 'pointer', fontSize: '12px' }}
                >
                  Re-parse Unmatched
                </button>
                <button
                  onClick={async () => {
                    try {
                      const r = await fetch('/api/telegram/refresh-ai-prices', { method: 'POST' })
                      if (!r.ok) { alert(`Refresh failed: HTTP ${r.status}`); return }
                      const d = await r.json()
                      alert(`AI price refresh: ${d.updated} updated, ${d.skipped} skipped (no parse match) from ${d.total} messages`)
                      loadTgMessages()
                      loadItems(filtersRef.current)
                    } catch (e) { alert(`Refresh error: ${e.message}`) }
                  }}
                  style={{ padding: '6px 12px', borderRadius: '6px', border: '1px solid #334155', background: '#1e293b', color: '#a78bfa', cursor: 'pointer', fontSize: '12px' }}
                >
                  Refresh AI Prices
                </button>
              </div>
              {tgMessages.length === 0 && (
                <div style={{ color: '#475569', fontSize: '13px' }}>
                  {setup && !setup.telegram.connected ? (
                    <>Telegram isn't connected. It's optional; <a href="#" style={{ color: '#93c5fd' }} onClick={e => { e.preventDefault(); setTab('settings') }}>set it up in Settings</a> to see dealer prices here.</>
                  ) : 'No messages yet.'}
                </div>
              )}
              {tgMessages.map(m => (
                <div key={m.id} style={styles.tgMsg}>
                  <div style={m.parsed ? styles.tgParsed : styles.tgUnparsed}>
                    {m.parsed ? '✓ Parsed' : '— Unmatched'}
                  </div>
                  <pre style={{ fontSize: '12px', whiteSpace: 'pre-wrap', color: '#94a3b8', fontFamily: 'monospace' }}>
                    {m.text}
                  </pre>
                  <div style={styles.tgTime}>{fmtDate(m.received_at)}</div>
                </div>
              ))}
            </div>
          )}

          {tab === 'history' && (
            <div>
              <button
                onClick={() => loadAlertHistory(true)}
                style={{ marginBottom: '12px', padding: '6px 12px', borderRadius: '6px', border: '1px solid #334155', background: '#1e293b', color: '#94a3b8', cursor: 'pointer', fontSize: '12px' }}
              >
                Refresh
              </button>
              {alertHistory.length === 0 && <div style={{ color: '#475569', fontSize: '13px' }}>No alerts sent yet.</div>}
              {alertHistory.map(a => (
                <div key={a.id} style={styles.histRow}>
                  <div>
                    <div style={{ color: '#e2e8f0', fontSize: '13px' }}>
                      {a.trigger_type} · <span style={{ color: '#64748b' }}>{a.source}</span>
                    </div>
                    <div style={{ color: '#64748b', fontSize: '11px' }}>
                      Item: {a.item_id} · Price: {fmt(a.price_at_alert)}
                      {a.premium_pct_at_alert != null && ` · +${a.premium_pct_at_alert.toFixed(1)}%`}
                      {a.ai_price_at_alert && ` · AI: ${fmt(a.ai_price_at_alert)}`}
                    </div>
                  </div>
                  <div style={{ color: '#475569', fontSize: '11px', textAlign: 'right', whiteSpace: 'nowrap' }}>
                    {fmtDate(a.sent_at)}
                  </div>
                </div>
              ))}
              {hasMoreHistory && (
                <button
                  onClick={() => loadAlertHistory(false)}
                  style={{ marginTop: '12px', width: '100%', padding: '8px', borderRadius: '6px', border: '1px solid #334155', background: '#1e293b', color: '#94a3b8', cursor: 'pointer', fontSize: '12px' }}
                >
                  Load more
                </button>
              )}
            </div>
          )}

          {isMobile && tab === 'alerts' && <AlertConfig />}

          {tab === 'settings' && (
            <Settings onStatusChange={() => { loadSetup(); loadStatus() }} onOpenAlerts={openAlertsPanel} />
          )}
        </div>

        {!isMobile && sidebarOpen && (
          <aside style={styles.sidebar(false)}>
            <div style={{ fontSize: '12px', fontWeight: 600, color: '#64748b', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: '12px' }}>
              Your Alerts
            </div>
            <AlertConfig />
          </aside>
        )}
      </div>
    </div>
  )
}
