import { useState, useEffect } from 'react'
import { AreaChart, Area, XAxis, YAxis, Tooltip, ReferenceArea, ResponsiveContainer } from 'recharts'

const GOLD = '#f59e0b'
const WINDOW_MS = 24 * 3600 * 1000

// COMEX gold: closed Friday 21:00 UTC → Sunday 22:00 UTC
function closedBands(windowStartMs, windowEndMs) {
  const bands = []
  const d = new Date(windowStartMs)
  d.setUTCHours(0, 0, 0, 0)

  while (d.getTime() <= windowEndMs) {
    const day = d.getUTCDay()
    if (day === 5) { // Friday — closed from 21:00 UTC to end of day
      const close = new Date(d); close.setUTCHours(21, 0, 0, 0)
      const eod = new Date(d); eod.setUTCDate(d.getUTCDate() + 1)
      bands.push({ x1: close.getTime(), x2: eod.getTime() })
    } else if (day === 6) { // Saturday — all closed
      const eod = new Date(d); eod.setUTCDate(d.getUTCDate() + 1)
      bands.push({ x1: d.getTime(), x2: eod.getTime() })
    } else if (day === 0) { // Sunday — closed until 22:00 UTC
      const open = new Date(d); open.setUTCHours(22, 0, 0, 0)
      bands.push({ x1: d.getTime(), x2: open.getTime() })
    }
    d.setUTCDate(d.getUTCDate() + 1)
  }

  return bands
    .map(b => ({ x1: Math.max(b.x1, windowStartMs), x2: Math.min(b.x2, windowEndMs) }))
    .filter(b => b.x2 > b.x1)
}

function CustomTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  const price = payload[0]?.value
  if (price == null) return null
  const time = new Date(label).toLocaleTimeString('en-US', {
    month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', hour12: true
  })
  return (
    <div style={{ background: '#1e293b', border: '1px solid #334155', borderRadius: '6px', padding: '6px 10px', fontSize: '12px' }}>
      <div style={{ color: '#64748b', marginBottom: '2px' }}>{time}</div>
      <div style={{ color: GOLD, fontWeight: 600 }}>
        ${price.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
      </div>
    </div>
  )
}

export default function SpotChart() {
  const [data, setData] = useState([])
  const [status, setStatus] = useState('loading')

  const load = async () => {
    try {
      const r = await fetch('/api/spot/history?hours=24')
      if (!r.ok) { setStatus('error'); return }
      const pts = await r.json()
      const mapped = pts
        .filter(p => p.gold != null && p.gold > 0)
        .map(p => ({
          ts: new Date(p.fetched_at.endsWith('Z') ? p.fetched_at : p.fetched_at + 'Z').getTime(),
          price: p.gold,
        }))
      setData(mapped)
      setStatus(mapped.length < 2 ? 'waiting' : 'ok')
    } catch { setStatus('error') }
  }

  useEffect(() => {
    load()
    const iv = setInterval(load, 15 * 60 * 1000)
    return () => clearInterval(iv)
  }, [])

  const placeholder = (msg) => (
    <div style={{ background: '#0c0f18', padding: '8px 16px 8px', borderBottom: '1px solid #1e293b' }}>
      <div style={{ fontSize: '10px', color: '#475569', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
        Gold Spot · 24h — <span style={{ color: '#334155' }}>{msg}</span>
      </div>
    </div>
  )

  if (status === 'error') return placeholder('endpoint unavailable — restart backend')
  if (status === 'waiting') return placeholder('accumulating data…')
  if (data.length < 2) return null

  const prices = data.map(d => d.price)
  const lo = Math.min(...prices)
  const hi = Math.max(...prices)
  const pad = (hi - lo) * 0.3 || 3

  const now = Date.now()
  const windowStart = now - WINDOW_MS
  const bands = closedBands(windowStart, now)

  const fmtTick = ts =>
    new Date(ts).toLocaleTimeString('en-US', { hour: 'numeric', hour12: true })

  return (
    <div style={{ background: '#0c0f18', padding: '8px 16px 2px', borderBottom: '1px solid #1e293b' }}>
      <div style={{ fontSize: '10px', color: '#475569', marginBottom: '2px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
        Gold Spot · 24h
      </div>
      <ResponsiveContainer width="100%" height={80}>
        <AreaChart data={data} margin={{ top: 4, right: 4, bottom: 0, left: 0 }}>
          <defs>
            <linearGradient id="goldGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor={GOLD} stopOpacity={0.25} />
              <stop offset="95%" stopColor={GOLD} stopOpacity={0} />
            </linearGradient>
          </defs>

          <XAxis
            dataKey="ts"
            type="number"
            scale="time"
            domain={[windowStart, now]}
            tickFormatter={fmtTick}
            tick={{ fontSize: 10, fill: '#475569' }}
            tickLine={false}
            axisLine={false}
            tickCount={6}
          />
          <YAxis
            domain={[lo - pad, hi + pad]}
            tickFormatter={v => `$${Math.round(v)}`}
            tick={{ fontSize: 10, fill: '#475569' }}
            tickLine={false}
            axisLine={false}
            width={48}
          />

          {bands.map((b, i) => (
            <ReferenceArea
              key={i}
              x1={b.x1}
              x2={b.x2}
              fill="rgba(100,116,139,0.12)"
              strokeOpacity={0}
              label={{ value: 'closed', position: 'insideTop', fill: '#334155', fontSize: 9 }}
            />
          ))}

          <Area
            type="monotone"
            dataKey="price"
            stroke={GOLD}
            strokeWidth={1.5}
            fill="url(#goldGrad)"
            dot={false}
            isAnimationActive={false}
          />

          <Tooltip content={<CustomTooltip />} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}
