import { useState, useEffect } from 'react'

const styles = {
  badge: {
    display: 'flex',
    flexWrap: 'wrap',
    gap: '6px 16px',
    alignItems: 'center',
    fontSize: '13px',
    color: '#94a3b8',
  },
  metal: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    gap: '1px',
  },
  label: { fontSize: '10px', textTransform: 'uppercase', letterSpacing: '0.05em', color: '#64748b' },
  value: { color: '#f8fafc', fontWeight: 600, fontSize: '13px' },
  age: { fontSize: '10px', color: '#475569' },
}

function fmt(v) {
  if (!v) return '—'
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 2 }).format(v)
}

export default function SpotPriceBadge() {
  const [spot, setSpot] = useState(null)
  const [age, setAge] = useState('')

  const load = async () => {
    try {
      const r = await fetch('/api/spot')
      if (r.ok) setSpot(await r.json())
    } catch {}
  }

  useEffect(() => {
    load()
    const iv = setInterval(load, 60_000)
    return () => clearInterval(iv)
  }, [])

  useEffect(() => {
    if (!spot?.fetched_at) return
    const tick = () => {
      const diff = Math.floor((Date.now() - new Date(spot.fetched_at + 'Z').getTime()) / 60_000)
      setAge(diff < 1 ? 'just now' : `${diff}m ago`)
    }
    tick()
    const iv = setInterval(tick, 30_000)
    return () => clearInterval(iv)
  }, [spot?.fetched_at])

  const ageMinutes = spot?.fetched_at
    ? Math.floor((Date.now() - new Date(spot.fetched_at + 'Z').getTime()) / 60_000)
    : null
  const ageColor = ageMinutes == null ? '#475569'
    : ageMinutes > 15 ? '#f87171'
    : ageMinutes > 5 ? '#fb923c'
    : '#475569'

  return (
    <div style={styles.badge}>
      {[
        { key: 'gold', label: 'Gold', emoji: '🥇' },
        { key: 'silver', label: 'Silver', emoji: '🥈' },
        { key: 'platinum', label: 'Platinum', emoji: '⬜' },
      ].map(({ key, label, emoji }) => (
        <div key={key} style={styles.metal}>
          <span style={styles.label}>{emoji} {label}</span>
          <span style={{ ...styles.value, color: spot?.[key] ? '#f8fafc' : '#f87171' }}>
            {fmt(spot?.[key])}/oz
          </span>
        </div>
      ))}
      {age && <span style={{ ...styles.age, color: ageColor }}>{age}{ageMinutes > 15 ? ' ⚠' : ''}</span>}
    </div>
  )
}
