import { useState, useEffect } from 'react'

const s = {
  wrap: { maxWidth: '640px', display: 'flex', flexDirection: 'column', gap: '20px', paddingBottom: '40px' },
  card: {
    background: '#1e293b', borderRadius: '10px', padding: '20px',
    display: 'flex', flexDirection: 'column', gap: '14px',
  },
  cardHead: { display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px' },
  h2: { fontSize: '15px', fontWeight: 700, color: '#f8fafc', margin: 0 },
  sub: { fontSize: '13px', color: '#94a3b8', lineHeight: 1.55, margin: 0 },
  label: { fontSize: '11px', textTransform: 'uppercase', letterSpacing: '0.05em', color: '#64748b', marginBottom: '6px', display: 'block' },
  input: {
    padding: '9px 11px', borderRadius: '6px', border: '1px solid #334155',
    background: '#0f172a', color: '#e2e8f0', fontSize: '14px', width: '100%', boxSizing: 'border-box',
  },
  row: { display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' },
  btn: { padding: '8px 16px', borderRadius: '6px', border: 'none', cursor: 'pointer', fontSize: '13px', fontWeight: 600 },
  primary: { background: '#1d4ed8', color: '#fff' },
  secondary: { background: '#334155', color: '#e2e8f0' },
  danger: { background: 'transparent', color: '#f87171', border: '1px solid #7f1d1d' },
  link: { color: '#93c5fd' },
  ol: { margin: 0, paddingLeft: '20px', fontSize: '13px', color: '#cbd5e1', lineHeight: 1.8 },
  badge: (tone) => {
    const t = {
      ok: ['rgba(34,197,94,0.12)', '#4ade80'],
      warn: ['rgba(250,204,21,0.12)', '#facc15'],
      off: ['rgba(100,116,139,0.15)', '#94a3b8'],
    }[tone]
    return { padding: '3px 10px', borderRadius: '999px', background: t[0], color: t[1], fontSize: '12px', fontWeight: 600, whiteSpace: 'nowrap' }
  },
  msg: (ok) => ({
    padding: '8px 12px', borderRadius: '6px', fontSize: '13px',
    background: ok ? 'rgba(34,197,94,0.1)' : 'rgba(239,68,68,0.1)',
    color: ok ? '#4ade80' : '#f87171',
  }),
  note: { padding: '10px 12px', borderRadius: '6px', background: 'rgba(250,204,21,0.08)', color: '#fde68a', fontSize: '13px', lineHeight: 1.5 },
  step: { fontSize: '12px', color: '#64748b', fontWeight: 600 },
}

async function api(method, url, body) {
  const r = await fetch(url, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  let data = null
  try { data = await r.json() } catch {}
  if (!r.ok) throw new Error(data?.detail || `Something went wrong (${r.status})`)
  return data
}

function Field({ label, ...props }) {
  return (
    <label style={{ display: 'block' }}>
      <span style={s.label}>{label}</span>
      <input style={s.input} {...props} />
    </label>
  )
}

function Message({ msg }) {
  if (!msg) return null
  return <div style={s.msg(msg.ok)}>{msg.text}</div>
}

// ---------------- Pushover ----------------

function PushoverCard({ status, onChange }) {
  const p = status.pushover
  const [editing, setEditing] = useState(!p.configured)
  const [token, setToken] = useState('')
  const [userKey, setUserKey] = useState('')
  const [busy, setBusy] = useState(false)
  const [testing, setTesting] = useState(false)
  const [msg, setMsg] = useState(null)

  useEffect(() => { if (!p.configured) setEditing(true) }, [p.configured])

  // Only send fields the person typed into, so "Change" can update just one
  const save = async () => {
    const body = {}
    if (token.trim()) body.app_token = token
    if (userKey.trim()) body.user_key = userKey
    setBusy(true); setMsg(null)
    try {
      const res = await api('PUT', '/api/setup/pushover', body)
      setToken(''); setUserKey('')
      if (res.configured) {
        setEditing(false)
        setMsg({ ok: true, text: 'Saved. Click Send test to make sure it reaches your phone.' })
      } else {
        setMsg({ ok: true, text: 'Saved. Add the other value to finish.' })
      }
      onChange()
    } catch (e) { setMsg({ ok: false, text: e.message }) }
    setBusy(false)
  }

  const test = async () => {
    setTesting(true); setMsg(null)
    try {
      await api('POST', '/api/setup/pushover/test')
      setMsg({ ok: true, text: 'Test sent. Check your phone.' })
    } catch (e) { setMsg({ ok: false, text: e.message }) }
    setTesting(false)
  }

  const needToken = !p.token_set
  const needKey = !p.user_key_set
  const canSave = (token.trim() || userKey.trim()) && !busy

  return (
    <div style={s.card}>
      <div style={s.cardHead}>
        <h2 style={s.h2}>1. Push notifications (Pushover)</h2>
        <span style={s.badge(p.configured ? 'ok' : 'warn')}>{p.configured ? 'Set up' : 'Needed'}</span>
      </div>
      <p style={s.sub}>Gold Alert sends alerts to your phone through the Pushover app. It needs two values from your Pushover account.</p>

      {editing ? (
        <>
          <ol style={s.ol}>
            <li>Install the Pushover app on your phone and sign in at <a style={s.link} href="https://pushover.net" target="_blank" rel="noreferrer">pushover.net</a></li>
            <li>Your <b>User Key</b> is shown at the top of the pushover.net dashboard</li>
            <li>For the <b>API token</b>, click <b>Create an Application/API Token</b> at the bottom of the dashboard, name it "Gold Alert", and copy its token</li>
          </ol>
          <Field
            label="Your User Key"
            value={userKey} onChange={e => setUserKey(e.target.value)}
            placeholder={p.user_key_set ? `Saved (${p.user_key_masked}). Leave blank to keep it.` : '30 letters and numbers'}
            autoComplete="off" spellCheck={false}
          />
          <Field
            label="API token"
            value={token} onChange={e => setToken(e.target.value)}
            placeholder={p.token_set ? `Saved (${p.token_masked}). Leave blank to keep it.` : '30 letters and numbers'}
            autoComplete="off" spellCheck={false}
            onKeyDown={e => { if (e.key === 'Enter' && canSave) save() }}
          />
          <div style={s.row}>
            <button style={{ ...s.btn, ...s.primary }} disabled={!canSave} onClick={save}>
              {busy ? 'Saving…' : 'Save'}
            </button>
            {p.configured && <button style={{ ...s.btn, ...s.secondary }} onClick={() => { setEditing(false); setMsg(null) }}>Cancel</button>}
            {(needToken || needKey) && !(needToken && needKey) && (
              <span style={{ fontSize: '12px', color: '#94a3b8' }}>Still needed: {needToken ? 'API token' : 'User Key'}</span>
            )}
          </div>
        </>
      ) : (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'auto 1fr', gap: '6px 14px', fontSize: '13px', color: '#cbd5e1' }}>
            <span style={{ color: '#64748b' }}>User Key</span><span style={{ fontFamily: 'monospace' }}>{p.user_key_masked}</span>
            <span style={{ color: '#64748b' }}>API token</span><span style={{ fontFamily: 'monospace' }}>{p.token_masked}</span>
          </div>
          <div style={s.row}>
            <button style={{ ...s.btn, ...s.primary }} disabled={testing} onClick={test}>{testing ? 'Sending…' : 'Send test'}</button>
            <button style={{ ...s.btn, ...s.secondary }} onClick={() => { setEditing(true); setMsg(null) }}>Change</button>
          </div>
        </>
      )}
      <Message msg={msg} />
    </div>
  )
}

// ---------------- Telegram ----------------

function TelegramCard({ status, onChange }) {
  const t = status.telegram
  const [stage, setStage] = useState(null) // null | 'creds' | 'phone' | 'code' | 'password'
  const [apiId, setApiId] = useState('')
  const [apiHash, setApiHash] = useState('')
  const [phone, setPhone] = useState('')
  const [code, setCode] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(null)

  const run = async (fn) => {
    setBusy(true); setMsg(null)
    try { await fn() } catch (e) { setMsg({ ok: false, text: e.message }) }
    setBusy(false)
  }

  const saveCreds = () => run(async () => {
    await api('PUT', '/api/setup/telegram/credentials', { api_id: apiId, api_hash: apiHash })
    setApiHash(''); setStage('phone'); onChange()
  })

  const sendCode = () => run(async () => {
    await api('POST', '/api/setup/telegram/send-code', { phone })
    setCode(''); setStage('code')
    setMsg({ ok: true, text: 'Code sent. Look for a message from "Telegram" in your Telegram app (not a text message).' })
  })

  const finish = (res) => {
    if (res.needs_password) { setStage('password'); setMsg(null); return }
    setStage(null); setPhone(''); setCode(''); setPassword('')
    setMsg({ ok: true, text: `Connected as ${res.account}. New channel posts will appear in the Telegram tab.` })
    onChange()
  }

  const verifyCode = () => run(async () => finish(await api('POST', '/api/setup/telegram/verify-code', { code })))
  const verifyPassword = () => run(async () => finish(await api('POST', '/api/setup/telegram/verify-password', { password })))

  const cancel = () => run(async () => {
    if (stage === 'code' || stage === 'password') await api('POST', '/api/setup/telegram/cancel')
    setStage(null); setMsg(null); onChange()
  })

  const disconnect = () => {
    if (!confirm('Log Gold Alert out of your Telegram account?')) return
    run(async () => { await api('POST', '/api/setup/telegram/disconnect'); setMsg(null); onChange() })
  }

  const forget = () => {
    if (!confirm('Remove your Telegram API ID and hash from Gold Alert?')) return
    run(async () => { await api('DELETE', '/api/setup/telegram/credentials'); setStage(null); setMsg(null); onChange() })
  }

  const badge = t.connected
    ? <span style={s.badge('ok')}>Connected</span>
    : t.credentials_set ? <span style={s.badge('warn')}>Not logged in</span>
    : <span style={s.badge('off')}>Optional · Off</span>

  const onEnter = (fn) => (e) => { if (e.key === 'Enter' && !busy) fn() }

  return (
    <div style={s.card}>
      <div style={s.cardHead}>
        <h2 style={s.h2}>2. Dealer prices from Telegram <span style={{ color: '#64748b', fontWeight: 400 }}>(optional)</span></h2>
        {badge}
      </div>
      <p style={s.sub}>
        Adds dealer buy prices from the "AI - Precious Metals Alerts" Telegram channel. Gold Alert reads the channel
        using your Telegram account, so join that channel in Telegram first. Skip this if you don't need it.
      </p>

      {/* Connected */}
      {t.connected && !stage && (
        <div style={s.row}>
          <span style={{ fontSize: '13px', color: '#cbd5e1' }}>Logged in as <b>{t.account || 'your account'}</b></span>
          <button style={{ ...s.btn, ...s.danger }} disabled={busy} onClick={disconnect}>Log out</button>
        </div>
      )}

      {/* Not started */}
      {!t.connected && !stage && (
        <div style={s.row}>
          <button style={{ ...s.btn, ...s.primary }} onClick={() => { setMsg(null); setStage(t.credentials_set ? 'phone' : 'creds') }}>
            {t.credentials_set ? 'Log in to Telegram' : 'Connect Telegram'}
          </button>
          {t.credentials_set && t.credentials_source === 'app' && (
            <button style={{ ...s.btn, ...s.danger }} disabled={busy} onClick={forget}>Remove API keys</button>
          )}
        </div>
      )}

      {/* Step 1: API credentials */}
      {stage === 'creds' && (
        <>
          <div style={s.step}>STEP 1 OF 3 · GET YOUR TELEGRAM API KEYS</div>
          <ol style={s.ol}>
            <li>Go to <a style={s.link} href="https://my.telegram.org/apps" target="_blank" rel="noreferrer">my.telegram.org/apps</a> and log in with your phone number</li>
            <li>Fill in the form: any App title (like "Gold Alert"), any short name, platform "Web"</li>
            <li>Copy <b>App api_id</b> and <b>App api_hash</b> into the boxes below</li>
          </ol>
          <Field label="App api_id" value={apiId} onChange={e => setApiId(e.target.value)} inputMode="numeric" placeholder="e.g. 1234567" autoComplete="off" />
          <Field label="App api_hash" value={apiHash} onChange={e => setApiHash(e.target.value)} placeholder="32 letters and numbers" autoComplete="off" spellCheck={false} onKeyDown={onEnter(saveCreds)} />
          <div style={s.row}>
            <button style={{ ...s.btn, ...s.primary }} disabled={busy || !apiId.trim() || !apiHash.trim()} onClick={saveCreds}>{busy ? 'Saving…' : 'Next'}</button>
            <button style={{ ...s.btn, ...s.secondary }} disabled={busy} onClick={cancel}>Cancel</button>
          </div>
        </>
      )}

      {/* Step 2: phone */}
      {stage === 'phone' && (
        <>
          <div style={s.step}>STEP 2 OF 3 · YOUR PHONE NUMBER</div>
          <p style={s.sub}>Enter the phone number on your Telegram account. Telegram will send you a login code.</p>
          <Field label="Phone number (with country code)" type="tel" value={phone} onChange={e => setPhone(e.target.value)} placeholder="+1 555 123 4567" autoComplete="tel" onKeyDown={onEnter(sendCode)} />
          <div style={s.row}>
            <button style={{ ...s.btn, ...s.primary }} disabled={busy || !phone.trim()} onClick={sendCode}>{busy ? 'Sending…' : 'Send code'}</button>
            <button style={{ ...s.btn, ...s.secondary }} disabled={busy} onClick={() => { setStage('creds'); setMsg(null); setApiId(t.api_id || '') }}>Change API keys</button>
            <button style={{ ...s.btn, ...s.secondary }} disabled={busy} onClick={cancel}>Cancel</button>
          </div>
        </>
      )}

      {/* Step 3: code */}
      {stage === 'code' && (
        <>
          <div style={s.step}>STEP 3 OF 3 · ENTER THE CODE</div>
          <Field label="Login code" value={code} onChange={e => setCode(e.target.value)} inputMode="numeric" placeholder="12345" autoComplete="one-time-code" autoFocus onKeyDown={onEnter(verifyCode)} />
          <div style={s.row}>
            <button style={{ ...s.btn, ...s.primary }} disabled={busy || !code.trim()} onClick={verifyCode}>{busy ? 'Checking…' : 'Log in'}</button>
            <button style={{ ...s.btn, ...s.secondary }} disabled={busy} onClick={sendCode}>Send a new code</button>
            <button style={{ ...s.btn, ...s.secondary }} disabled={busy} onClick={cancel}>Cancel</button>
          </div>
        </>
      )}

      {/* Step 3b: 2FA password */}
      {stage === 'password' && (
        <>
          <div style={s.step}>ONE MORE STEP · TWO-STEP VERIFICATION</div>
          <p style={s.sub}>Your Telegram account has a password set (Settings → Privacy and Security → Two-Step Verification in the Telegram app). Enter it to finish.</p>
          <Field label="Telegram password" type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" autoFocus onKeyDown={onEnter(verifyPassword)} />
          <div style={s.row}>
            <button style={{ ...s.btn, ...s.primary }} disabled={busy || !password} onClick={verifyPassword}>{busy ? 'Checking…' : 'Finish'}</button>
            <button style={{ ...s.btn, ...s.secondary }} disabled={busy} onClick={cancel}>Cancel</button>
          </div>
        </>
      )}

      <Message msg={msg} />
      {!t.connected && stage && (
        <p style={{ ...s.sub, fontSize: '12px', color: '#64748b' }}>
          Your phone number, code and password go straight to Telegram and aren't saved. Gold Alert keeps only the
          login session on this server, so treat this server like a logged-in device.
        </p>
      )}
    </div>
  )
}

// ---------------- Page ----------------

export default function Settings({ onStatusChange, onOpenAlerts }) {
  const [status, setStatus] = useState(null)
  const [error, setError] = useState(null)

  const load = async () => {
    try { setStatus(await api('GET', '/api/setup/status')); setError(null) }
    catch (e) { setError(e.message) }
    onStatusChange?.()
  }

  useEffect(() => {
    load()
    const onSaved = () => load()
    window.addEventListener('goldalert:alerts-saved', onSaved)
    return () => window.removeEventListener('goldalert:alerts-saved', onSaved)
  }, [])

  if (error) return <div style={s.msg(false)}>{error}</div>
  if (!status) return <div style={{ color: '#475569', padding: '40px', textAlign: 'center' }}>Loading…</div>

  return (
    <div style={s.wrap}>
      {!status.admin_password_set && (
        <div style={s.note}>
          <b>No password set.</b> Anyone who can reach this page can see and change these settings. If Gold Alert is
          reachable from outside your home network, set <code>ADMIN_PASSWORD</code> in your <code>.env</code> file and restart it.
        </div>
      )}
      <PushoverCard status={status} onChange={load} />
      <TelegramCard status={status} onChange={load} />
      <div style={s.card}>
        <div style={s.cardHead}>
          <h2 style={s.h2}>3. Choose your alerts</h2>
          <span style={s.badge(status.alerts_configured ? 'ok' : 'warn')}>{status.alerts_configured ? 'Set up' : 'Needed'}</span>
        </div>
        <p style={s.sub}>
          Pick the metals, item types, and maximum premium you care about, then click <b>Save</b>. You'll only be
          notified about items that match.
        </p>
        <div style={s.row}>
          <button style={{ ...s.btn, ...(status.alerts_configured ? s.secondary : s.primary) }} onClick={onOpenAlerts}>
            {status.alerts_configured ? 'Edit alerts' : 'Choose alerts'}
          </button>
        </div>
      </div>
    </div>
  )
}
