import { useState, useEffect } from 'react'

const s = {
  panel: {
    background: '#1e293b',
    borderRadius: '10px',
    padding: '20px',
    display: 'flex',
    flexDirection: 'column',
    gap: '16px',
  },
  section: { display: 'flex', flexDirection: 'column', gap: '8px' },
  label: { fontSize: '11px', textTransform: 'uppercase', letterSpacing: '0.05em', color: '#64748b' },
  input: {
    padding: '7px 10px',
    borderRadius: '6px',
    border: '1px solid #334155',
    background: '#0f172a',
    color: '#e2e8f0',
    fontSize: '13px',
    width: '100%',
  },
  row: { display: 'flex', gap: '8px', alignItems: 'center' },
  btn: {
    padding: '7px 14px',
    borderRadius: '6px',
    border: 'none',
    cursor: 'pointer',
    fontSize: '13px',
    fontWeight: 600,
  },
  btnPrimary: { background: '#1d4ed8', color: '#fff' },
  btnSecondary: { background: '#334155', color: '#e2e8f0' },
  btnDanger: { background: '#7f1d1d', color: '#fca5a5' },
  btnSuccess: { background: '#14532d', color: '#86efac' },
  toggle: {
    display: 'flex', alignItems: 'center', gap: '8px',
    fontSize: '13px', cursor: 'pointer', userSelect: 'none',
  },
  checkbox: { width: '16px', height: '16px', cursor: 'pointer', accentColor: '#3b82f6' },
  divider: { borderTop: '1px solid #334155' },
  userItem: {
    padding: '8px 12px',
    borderRadius: '6px',
    cursor: 'pointer',
    fontSize: '13px',
    transition: 'background 0.1s',
  },
  status: (ok) => ({
    padding: '6px 10px',
    borderRadius: '6px',
    background: ok ? 'rgba(34,197,94,0.1)' : 'rgba(239,68,68,0.1)',
    color: ok ? '#4ade80' : '#f87171',
    fontSize: '12px',
  }),
}

const METALS = ['gold', 'silver', 'platinum']
const TYPES = ['bar', 'coin', 'round']
const SOURCES = ['costco', 'aligned_incentives']
const WEIGHTS = ['fractional', 'one_oz', 'large']
const WEIGHT_LABELS = { fractional: 'Fractional (<1 oz)', one_oz: '1 oz', large: 'Large (>1 oz)' }

function MultiCheck({ options, value, onChange, labels = {} }) {
  const toggle = opt => {
    const next = value.includes(opt)
      ? value.filter(v => v !== opt)
      : [...value, opt]
    if (next.length > 0) onChange(next)
  }
  return (
    <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
      {options.map(opt => (
        <label key={opt} style={s.toggle}>
          <input
            type="checkbox"
            style={s.checkbox}
            checked={value.includes(opt)}
            onChange={() => toggle(opt)}
          />
          {labels[opt] || opt.charAt(0).toUpperCase() + opt.slice(1)}
        </label>
      ))}
    </div>
  )
}

function defaultConfig() {
  return {
    max_premium_pct: '',
    max_ai_premium_pct: '',
    min_price: '',
    max_price: '',
    min_profit_pct: '',
    in_stock_only: true,
    metals: ['gold', 'silver', 'platinum'],
    item_types: ['bar', 'coin', 'round'],
    notify_on_restock: true,
    notify_on_price_drop: false,
    price_drop_threshold_pct: '',
    notify_source: ['costco', 'aligned_incentives'],
    high_priority_threshold_pct: 3,
    weight_categories: ['fractional', 'one_oz', 'large'],
  }
}

export default function AlertConfig() {
  const [users, setUsers] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [newUsername, setNewUsername] = useState('')
  const [form, setForm] = useState({ username: '', pushover_user_key: '', pushover_app_token: '' })
  const [config, setConfig] = useState(defaultConfig())
  const [status, setStatus] = useState('')
  const [testStatus, setTestStatus] = useState('')
  const [creating, setCreating] = useState(false)
  const [addingUser, setAddingUser] = useState(false)

  const loadUsers = async () => {
    try {
      const r = await fetch('/api/users')
      if (r.ok) {
        const list = await r.json()
        setUsers(list)
        return list
      }
    } catch {}
    return []
  }

  // Most installs have one person: open their alerts straight away
  useEffect(() => {
    loadUsers().then(list => { if (list.length > 0) selectUser(list[0]) })
  }, [])

  const selectUser = (user) => {
    setSelectedId(user.id)
    setForm({
      username: user.username,
      pushover_user_key: user.pushover_user_key || '',
      pushover_app_token: user.pushover_app_token || '',
    })
    const cfg = user.alert_configs?.[0]
    if (cfg) {
      setConfig({
        max_premium_pct: cfg.max_premium_pct ?? '',
        max_ai_premium_pct: cfg.max_ai_premium_pct ?? '',
        min_price: cfg.min_price ?? '',
        max_price: cfg.max_price ?? '',
        min_profit_pct: cfg.min_profit_pct ?? '',
        in_stock_only: cfg.in_stock_only ?? true,
        metals: cfg.metals ?? METALS,
        item_types: cfg.item_types ?? TYPES,
        notify_on_restock: cfg.notify_on_restock ?? true,
        notify_on_price_drop: cfg.notify_on_price_drop ?? false,
        price_drop_threshold_pct: cfg.price_drop_threshold_pct ?? '',
        notify_source: cfg.notify_source ?? SOURCES,
        high_priority_threshold_pct: cfg.high_priority_threshold_pct ?? 3,
        weight_categories: cfg.weight_categories ?? WEIGHTS,
      })
    } else {
      setConfig(defaultConfig())
    }
    setStatus('')
  }

  const createUser = async () => {
    if (!newUsername.trim() || addingUser) return
    setAddingUser(true)
    try {
      const r = await fetch('/api/users', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: newUsername.trim() }),
      })
      if (r.ok) {
        const user = await r.json()
        setNewUsername('')
        setCreating(false)
        await loadUsers()
        selectUser(user)
      }
    } catch {} finally {
      setAddingUser(false)
    }
  }

  const saveUser = async () => {
    if (!selectedId) return
    try {
      const r = await fetch(`/api/users/${selectedId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pushover_user_key: form.pushover_user_key || null,
          pushover_app_token: form.pushover_app_token || null,
        }),
      })
      if (!r.ok) { setStatus('error'); return }

      const cfgPayload = {
        ...config,
        max_premium_pct: config.max_premium_pct !== '' ? Number(config.max_premium_pct) : null,
        max_ai_premium_pct: config.max_ai_premium_pct !== '' ? Number(config.max_ai_premium_pct) : null,
        min_price: config.min_price !== '' ? Number(config.min_price) : null,
        max_price: config.max_price !== '' ? Number(config.max_price) : null,
        min_profit_pct: config.min_profit_pct !== '' ? Number(config.min_profit_pct) : null,
        price_drop_threshold_pct: config.price_drop_threshold_pct !== '' ? Number(config.price_drop_threshold_pct) : null,
        high_priority_threshold_pct: Number(config.high_priority_threshold_pct) || 3,
      }
      const cr = await fetch(`/api/users/${selectedId}/alert-config`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(cfgPayload),
      })
      if (cr.ok) {
        setStatus('saved'); await loadUsers()
        window.dispatchEvent(new Event('goldalert:alerts-saved'))
      }
      else setStatus('error')
    } catch { setStatus('error') }
    setTimeout(() => setStatus(''), 3000)
  }

  const deleteUser = async () => {
    if (!selectedId || !window.confirm('Delete this user and all their alerts?')) return
    await fetch(`/api/users/${selectedId}`, { method: 'DELETE' })
    setSelectedId(null)
    setForm({ username: '', pushover_user_key: '', pushover_app_token: '' })
    setConfig(defaultConfig())
    const list = await loadUsers()
    if (list.length > 0) selectUser(list[0])
  }

  const sendTest = async () => {
    if (!selectedId) return
    setTestStatus('sending')
    try {
      const r = await fetch(`/api/alerts/test?user_id=${selectedId}`, { method: 'POST' })
      if (r.ok) {
        const data = await r.json()
        setTestStatus(data.success ? 'sent' : 'error')
      } else {
        setTestStatus('error')
      }
    } catch { setTestStatus('error') }
    setTimeout(() => setTestStatus(''), 4000)
  }

  const set = (k, v) => setConfig(c => ({ ...c, [k]: v }))

  return (
    <div style={s.panel}>
      {users.length > 1 && (
        <div style={s.section}>
          <div style={s.label}>People</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
            {users.map(u => (
              <div
                key={u.id}
                style={{
                  ...s.userItem,
                  background: u.id === selectedId ? '#1d4ed8' : '#1e293b',
                  color: u.id === selectedId ? '#fff' : '#94a3b8',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                }}
                onClick={() => selectUser(u)}
              >
                <span>{u.username}</span>
                <span style={{ fontSize: '11px', color: u.id === selectedId ? 'rgba(255,255,255,0.6)' : '#475569' }}>
                  {u.id === selectedId ? 'editing' : 'edit →'}
                </span>
                {!u.alert_enabled && <span style={{ color: '#475569', fontSize: '11px' }}>(off)</span>}
              </div>
            ))}
          </div>
        </div>
      )}

      {selectedId && (
        <>
          {users.length > 1 && <div style={s.divider} />}

          {users.length > 1 && (
            <div style={s.section}>
              <div style={s.label}>Send {form.username}'s alerts to (optional)</div>
              <input
                style={s.input}
                placeholder="Their Pushover User Key; blank uses the key in Settings"
                value={form.pushover_user_key}
                onChange={e => setForm(f => ({ ...f, pushover_user_key: e.target.value }))}
                autoComplete="off"
                spellCheck={false}
              />
            </div>
          )}

          {users.length > 1 && <div style={s.divider} />}

          <div style={s.section}>
            <div style={s.label}>Alert Thresholds</div>
            <div style={s.row}>
              <div style={{ flex: 1 }}>
                <div style={{ ...s.label, marginBottom: '4px' }}>Max Costco Premium %</div>
                <input style={s.input} type="number" placeholder="e.g. 5" value={config.max_premium_pct}
                  onChange={e => set('max_premium_pct', e.target.value)} />
              </div>
              <div style={{ flex: 1 }}>
                <div style={{ ...s.label, marginBottom: '4px' }}>Max AI Premium %</div>
                <input style={s.input} type="number" placeholder="e.g. 4" value={config.max_ai_premium_pct}
                  onChange={e => set('max_ai_premium_pct', e.target.value)} />
              </div>
            </div>
            <div style={s.row}>
              <div style={{ flex: 1 }}>
                <div style={{ ...s.label, marginBottom: '4px' }}>Min Price</div>
                <input style={s.input} type="number" placeholder="$" value={config.min_price}
                  onChange={e => set('min_price', e.target.value)} />
              </div>
              <div style={{ flex: 1 }}>
                <div style={{ ...s.label, marginBottom: '4px' }}>Max Price</div>
                <input style={s.input} type="number" placeholder="$" value={config.max_price}
                  onChange={e => set('max_price', e.target.value)} />
              </div>
            </div>
            <div style={s.row}>
              <div style={{ flex: 1 }}>
                <div style={{ ...s.label, marginBottom: '4px' }}>Min Resale % (vs Pure or dealer bid)</div>
                <input style={s.input} type="number" step="0.1" placeholder="e.g. -2" value={config.min_profit_pct}
                  onChange={e => set('min_profit_pct', e.target.value)} />
                <div style={{ color: '#64748b', fontSize: '11px', marginTop: '4px' }}>
                  Negative is fine: -2 means alert when you'd lose less than 2% reselling.
                </div>
              </div>
              <div style={{ flex: 1 }}>
                <div style={{ ...s.label, marginBottom: '4px' }}>High Priority Below Premium %</div>
                <input style={s.input} type="number" placeholder="3" value={config.high_priority_threshold_pct}
                  onChange={e => set('high_priority_threshold_pct', e.target.value)} />
              </div>
            </div>
          </div>

          <div style={s.section}>
            <div style={s.label}>Metals</div>
            <MultiCheck options={METALS} value={config.metals} onChange={v => set('metals', v)} />
          </div>

          <div style={s.section}>
            <div style={s.label}>Item Types</div>
            <MultiCheck options={TYPES} value={config.item_types} onChange={v => set('item_types', v)} />
          </div>

          <div style={s.section}>
            <div style={s.label}>Weight Categories</div>
            <MultiCheck options={WEIGHTS} value={config.weight_categories} onChange={v => set('weight_categories', v)} labels={WEIGHT_LABELS} />
          </div>

          <div style={s.section}>
            <div style={s.label}>Notify Sources</div>
            <MultiCheck options={SOURCES} value={config.notify_source} onChange={v => set('notify_source', v)} />
          </div>

          <div style={s.section}>
            <div style={s.label}>Triggers</div>
            <label style={s.toggle}>
              <input type="checkbox" style={s.checkbox} checked={config.in_stock_only}
                onChange={e => set('in_stock_only', e.target.checked)} />
              In-stock items only
            </label>
            <label style={s.toggle}>
              <input type="checkbox" style={s.checkbox} checked={config.notify_on_restock}
                onChange={e => set('notify_on_restock', e.target.checked)} />
              Notify on restock
            </label>
            <label style={s.toggle}>
              <input type="checkbox" style={s.checkbox} checked={config.notify_on_price_drop}
                onChange={e => set('notify_on_price_drop', e.target.checked)} />
              Notify on price drop
            </label>
            {config.notify_on_price_drop && (
              <input style={s.input} type="number" placeholder="Drop % threshold"
                value={config.price_drop_threshold_pct}
                onChange={e => set('price_drop_threshold_pct', e.target.value)} />
            )}
          </div>

          <div style={s.divider} />

          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            <button style={{ ...s.btn, ...s.btnPrimary, flex: 1 }} onClick={saveUser}>Save</button>
            {users.length > 1 && (
              <button style={{ ...s.btn, ...s.btnSuccess }} onClick={sendTest}>
                {testStatus === 'sending' ? 'Sending…' : testStatus === 'sent' ? 'Sent!' : testStatus === 'error' ? 'Failed' : 'Test Push'}
              </button>
            )}
            {users.length > 1 && <button style={{ ...s.btn, ...s.btnDanger }} onClick={deleteUser}>Delete</button>}
          </div>

          {status && (
            <div style={s.status(status === 'saved')}>
              {status === 'saved' ? '✓ Saved successfully' : '✗ Save failed'}
            </div>
          )}
        </>
      )}

      <div style={s.divider} />
      {creating ? (
        <div style={s.row}>
          <input
            style={{ ...s.input, flex: 1 }}
            placeholder="Name"
            value={newUsername}
            onChange={e => setNewUsername(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && createUser()}
            autoFocus
          />
          <button style={{ ...s.btn, ...s.btnPrimary }} onClick={createUser} disabled={addingUser}>{addingUser ? '…' : 'Add'}</button>
          <button style={{ ...s.btn, ...s.btnSecondary }} onClick={() => setCreating(false)}>Cancel</button>
        </div>
      ) : (
        <button
          style={{ background: 'none', border: 'none', color: '#64748b', cursor: 'pointer', fontSize: '12px', textAlign: 'left', padding: 0 }}
          onClick={() => setCreating(true)}
        >
          + Add another person with their own alerts
        </button>
      )}
    </div>
  )
}
