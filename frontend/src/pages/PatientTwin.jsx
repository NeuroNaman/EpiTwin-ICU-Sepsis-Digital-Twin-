import { useParams, useNavigate } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { useStore, API_BASE } from '../store/useStore'
import { DigitalTwin } from '../components/three/DigitalTwin'
import { useWebSocket } from '../hooks/useWebSocket'
import { WaveformChart } from '../components/charts/CyberChart'

// Converts DB vital_history rows to chart-friendly format
function vitalsToHistory(rows) {
  return (rows || []).map((v, i) => ({
    h: `T-${rows.length - i}`,
    bp: v.blood_pressure ?? v.bp ?? 110,
    hr: v.heart_rate ?? v.hr ?? 90,
    glucose: v.glucose ?? 130,
    inflammation: v.inflammation ?? 2.0,
    risk: v.risk ?? 0.4,
  }))
}

function VitalPanel({ label, value, unit, color, data, dataKey }) {
  return (
    <div className="card" style={{ padding: 16, borderLeft: `2px solid ${color}30` }}>
      <div style={{ fontSize: '10px', color: 'var(--text-tertiary)', fontWeight: 600, marginBottom: 4,
        textTransform: 'uppercase', letterSpacing: '0.08em' }}>{label}</div>
      <motion.div animate={{ opacity: [0.85, 1, 0.85] }} transition={{ duration: 2, repeat: Infinity }}>
        <span style={{ fontSize: '1.8rem', fontWeight: 800, color, fontFamily: 'var(--font-mono)', lineHeight: 1,
          textShadow: `0 0 16px ${color}66` }}>{value ?? '—'}</span>
        <span style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginLeft: 4 }}>{unit}</span>
      </motion.div>
      <div style={{ marginTop: 10 }}>
        {/* WaveformChart is a pure CSS chart — no ResponsiveContainer, no width=-1 warning */}
        <WaveformChart data={data.slice(-16).map(d => ({ v: d[dataKey] }))} color={color} height={42} />
      </div>
    </div>
  )
}

function AttentionHeatmap() {
  const vitals = ['Blood Pressure', 'Heart Rate', 'Glucose', 'Inflammation']
  const data = vitals.map(() => Array.from({ length: 12 }, () => Math.random()))
  return (
    <div className="card" style={{ padding: 20 }}>
      <h4 style={{ fontSize: '13px', marginBottom: 4 }}>TFT Attention Weights</h4>
      <p style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginBottom: 14 }}>Which vitals triggered this alert?</p>
      <div style={{ display: 'grid', gap: 6 }}>
        {vitals.map((v, vi) => (
          <div key={v} style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <div style={{ width: 105, fontSize: '11px', color: 'var(--text-secondary)', textAlign: 'right', flexShrink: 0 }}>{v}</div>
            <div style={{ display: 'flex', gap: 2, flex: 1 }}>
              {data[vi].map((w, ti) => (
                <div key={ti} style={{
                  flex: 1, height: 20, borderRadius: 3,
                  background: `rgba(0,212,255,${w * 0.85 + 0.04})`,
                  boxShadow: w > 0.65 ? `0 0 6px rgba(0,212,255,${w * 0.5})` : 'none',
                  transition: 'all 0.3s',
                }} />
              ))}
            </div>
          </div>
        ))}
        <div style={{ display: 'flex', gap: 10 }}>
          <div style={{ width: 105 }} />
          <div style={{ flex: 1, display: 'flex', justifyContent: 'space-between', fontSize: '9px', color: 'var(--text-tertiary)', fontFamily: 'var(--font-mono)' }}>
            <span>T-12h</span><span>T-6h</span><span>Now</span>
          </div>
        </div>
      </div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 10 }}>
        <span style={{ fontSize: '10px', color: 'var(--text-tertiary)' }}>Low</span>
        <div style={{ flex: 1, height: 4, borderRadius: 2,
          background: 'linear-gradient(90deg, rgba(0,212,255,0.06), rgba(0,212,255,0.9))',
          boxShadow: '0 0 8px rgba(0,212,255,0.3)' }} />
        <span style={{ fontSize: '10px', color: 'var(--text-tertiary)' }}>High</span>
      </div>
    </div>
  )
}

export default function PatientTwin() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { token, liveVitals } = useStore()
  const [history, setHistory]   = useState([])
  const [profile, setProfile]   = useState(null)
  const [risk, setRisk]         = useState(0.5)
  const [shapData, setShapData] = useState(null)
  const [attData, setAttData]   = useState(null)
  const [tftData, setTftData]   = useState(null)

  useWebSocket(id)
  // Use live WebSocket vitals if available, else last history reading
  const fallbackVital = history[history.length - 1] || {}
  const live = liveVitals[id] ? {
    bp: liveVitals[id].blood_pressure ?? liveVitals[id].bp,
    hr: liveVitals[id].heart_rate ?? liveVitals[id].hr,
    glucose: liveVitals[id].glucose,
    inflammation: liveVitals[id].inflammation,
  } : fallbackVital
  const riskColor = risk > 0.7 ? 'var(--rose)' : risk > 0.45 ? 'var(--amber)' : 'var(--emerald)'

  const [tab, setTab] = useState('twin')
  const [progression, setProgression] = useState(null)
  const [progLoading, setProgLoading] = useState(false)
  const [obsForm, setObsForm] = useState({ blood_pressure: '110', glucose: '130', heart_rate: '88', inflammation: '2.5' })
  const [obsResult, setObsResult] = useState(null)
  const [obsLoading, setObsLoading] = useState(false)

  const fetchProgression = async () => {
    const numId = parseInt(id)
    if (isNaN(numId) || !token) return
    setProgLoading(true)
    try {
      const res = await fetch(`${API_BASE}/patient/${numId}/progression`, { headers: { Authorization: `Bearer ${token}` } })
      if (res.ok) setProgression(await res.json())
    } catch {}
    setProgLoading(false)
  }

  const submitObservation = async () => {
    const numId = parseInt(id)
    if (isNaN(numId) || !token) return
    setObsLoading(true); setObsResult(null)
    try {
      const res = await fetch(`${API_BASE}/patient/${numId}/observation`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          blood_pressure: parseFloat(obsForm.blood_pressure) || 110,
          glucose: parseFloat(obsForm.glucose) || 130,
          heart_rate: parseFloat(obsForm.heart_rate) || 88,
          inflammation: parseFloat(obsForm.inflammation) || 1.5,
        }),
      })
      if (res.ok) setObsResult(await res.json())
    } catch {}
    setObsLoading(false)
  }

  // Load real patient profile + vitals history from DB
  useEffect(() => {
    if (!token || !id) return
    const numId = parseInt(id)
    if (isNaN(numId)) return

    // 1. Profile + vitals history
    fetch(`${API_BASE}/patient/${numId}/profile`, { headers: { Authorization: `Bearer ${token}` } })
      .then(r => r.ok ? r.json() : null)
      .then(d => {
        if (d) {
          setProfile(d)
          if (d.vital_history?.length) setHistory(vitalsToHistory(d.vital_history))
        }
      }).catch(() => {})

    // 2. Real baseline risk from LSTM progression
    fetch(`${API_BASE}/patient/${numId}/progression`, { headers: { Authorization: `Bearer ${token}` } })
      .then(r => r.ok ? r.json() : null)
      .then(d => { if (d?.baseline_score != null) setRisk(d.baseline_score) })
      .catch(() => {})

    // 3. Real SHAP feature importance
    fetch(`${API_BASE}/explain/patient/${numId}`, { headers: { Authorization: `Bearer ${token}` } })
      .then(r => r.ok ? r.json() : null)
      .then(d => { if (d?.top_factors) setShapData(d.top_factors) })
      .catch(() => {})

    // 4. TFT attention weights
    fetch(`${API_BASE}/tft/patient/${numId}/attention`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ future_steps: 6 }),
    }).then(r => r.ok ? r.json() : null)
      .then(d => { if (d?.attention_weights) setAttData(d.attention_weights) })
      .catch(() => {})

    // 5. TFT simulation
    fetch(`${API_BASE}/tft/patient/${numId}/simulate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ treatment: 'antibiotics', future_steps: 6 }),
    }).then(r => r.ok ? r.json() : null).then(d => { if (d) setTftData(d) }).catch(() => {})
  }, [id, token])

  return (
    <div className="page" style={{ minHeight: '100vh' }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 14, marginBottom: 24 }}>
        <button className="btn btn-ghost btn-sm" onClick={() => navigate('/dashboard')}>← Back</button>
        <div style={{ flex: 1 }}>
          <h1 className="page-title" style={{ marginBottom: 2 }}>
            Digital Twin —{' '}
            <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--indigo)' }}>
              {profile?.name || `Patient ${id}`}
            </span>
          </h1>
          <p className="page-subtitle">Real-time physiological model · WebSocket streaming</p>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <button className="btn btn-secondary btn-sm" onClick={() => navigate(`/counterfactual/${id}`)}>What-If →</button>
          <button className="btn btn-secondary btn-sm" onClick={() => navigate(`/phenotype/${id}`)}>Phenotype →</button>
          <button className="btn btn-primary btn-sm" onClick={() => navigate(`/agent?patient=${id}`)}>AI Agent →</button>
        </div>
      </div>

      {/* Tabs */}
      <div style={{ display: 'flex', gap: 4, marginBottom: 20, borderBottom: '1px solid var(--border-muted)' }}>
        {[{ id: 'twin', label: '⬡ Digital Twin' }, { id: 'progression', label: '📈 Progression' }, { id: 'observation', label: '🩺 Log Vital' }].map(t => (
          <button key={t.id} onClick={() => { setTab(t.id); if (t.id === 'progression' && !progression) fetchProgression() }}
            style={{ padding: '10px 18px', background: 'none', border: 'none', cursor: 'pointer', fontSize: '14px',
              color: tab === t.id ? 'var(--indigo)' : 'var(--text-tertiary)',
              fontWeight: tab === t.id ? 600 : 400,
              borderBottom: `2px solid ${tab === t.id ? 'var(--indigo)' : 'transparent'}`,
              marginBottom: '-1px', transition: 'all 0.15s' }}>
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'twin' && (
        <div style={{ display: 'grid', gridTemplateColumns: '240px 1fr 280px', gap: 16 }}>
        {/* Left: live vitals */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <VitalPanel label="Heart Rate" value={live.hr} unit="bpm" color="var(--rose)" data={history} dataKey="hr" />
          <VitalPanel label="Blood Pressure" value={live.bp} unit="mmHg" color="var(--indigo)" data={history} dataKey="bp" />
          <VitalPanel label="Glucose" value={live.glucose} unit="mg/dL" color="var(--amber)" data={history} dataKey="glucose" />
          <VitalPanel label="Inflammation" value={live.inflammation} unit="U/L" color="var(--violet)" data={history} dataKey="inflammation" />
        </div>

        {/* Center: 3D Twin + risk */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="card" style={{ flex: 1, minHeight: 400, position: 'relative', overflow: 'hidden', background: '#06080f', border: '1px solid var(--border-muted)' }}>
            <DigitalTwin risk={risk} vitals={live} rotate showLabels height="100%" />
            {/* Overlay: risk badge */}
            <div style={{ position: 'absolute', bottom: 16, left: '50%', transform: 'translateX(-50%)',
              textAlign: 'center', zIndex: 10 }}>
              <div style={{ display: 'inline-flex', flexDirection: 'column', alignItems: 'center',
                background: 'rgba(13,17,23,0.85)', backdropFilter: 'blur(8px)',
                border: `1px solid ${riskColor}40`, borderRadius: 12, padding: '12px 24px' }}>
                <div style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginBottom: 4, fontWeight: 500, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                  Sepsis Risk
                </div>
                <div style={{ fontSize: '2.8rem', fontWeight: 800, color: riskColor, fontFamily: 'var(--font-mono)', lineHeight: 1 }}>
                  {Math.round(risk * 100)}%
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 6 }}>
                  <div className={`status-dot ${risk > 0.7 ? 'critical' : risk > 0.45 ? 'warning' : 'stable'}`} />
                  <span style={{ fontSize: '12px', color: riskColor }}>
                    {risk > 0.7 ? 'Critical — Act now' : risk > 0.45 ? 'Warning — Monitor' : 'Stable'}
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* Risk timeline — pure SVG, no ResponsiveContainer */}
          <div className="card" style={{ padding: 20 }}>
            <h4 style={{ fontSize: '13px', marginBottom: 14 }}>Risk Trajectory — 24h</h4>
            {(() => {
              const W = 400, H = 80
              const data = history
              const n = data.length
              const yS = v => H - Math.min(Math.max(v, 0), 1) * H
              const xS = i => (i / Math.max(n - 1, 1)) * W
              const path = data.map((d, i) => `${i === 0 ? 'M' : 'L'}${xS(i).toFixed(1)},${yS(d.risk).toFixed(1)}`).join(' ')
              const area = `${path} L${W},${H} L0,${H} Z`
              return (
                <svg width="100%" viewBox={`0 0 ${W} ${H}`} style={{ display: 'block', overflow: 'visible' }}>
                  <defs>
                    <linearGradient id="riskGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor={riskColor} stopOpacity="0.25" />
                      <stop offset="100%" stopColor={riskColor} stopOpacity="0" />
                    </linearGradient>
                  </defs>
                  <path d={area} fill="url(#riskGrad)" />
                  <path d={path} fill="none" stroke={riskColor} strokeWidth={2}
                    style={{ filter: `drop-shadow(0 0 4px ${riskColor}88)` }} />
                </svg>
              )
            })()}
          </div>
        </div>

        {/* Right: AI */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {/* TFT Attention Heatmap — real data if loaded */}
          <div className="card" style={{ padding: 20 }}>
            <h4 style={{ fontSize: '13px', marginBottom: 4 }}>TFT Attention Weights</h4>
            <p style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginBottom: 14 }}>Which vitals triggered this alert?</p>
            {(() => {
              const vitals = ['Blood Pressure', 'Heart Rate', 'Glucose', 'Inflammation']
              // Use real TFT attention data or show loading state
              const rows = attData && attData.length >= 4
                ? attData.slice(0, 4)
                : vitals.map((_, vi) => Array.from({ length: 12 }, (__, ti) =>
                    vi === 1 ? (ti > 8 ? 0.7 + ti * 0.02 : 0.2) : 0.1 + Math.sin(ti + vi) * 0.1 + 0.15))
              return (
                <div style={{ display: 'grid', gap: 6 }}>
                  {vitals.map((v, vi) => (
                    <div key={v} style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                      <div style={{ width: 105, fontSize: '11px', color: 'var(--text-secondary)', textAlign: 'right', flexShrink: 0 }}>{v}</div>
                      <div style={{ display: 'flex', gap: 2, flex: 1 }}>
                        {(rows[vi] || []).map((w, ti) => (
                          <div key={ti} style={{ flex: 1, height: 20, borderRadius: 3,
                            background: `rgba(0,212,255,${Math.min(0.9, w * 0.85 + 0.04)})`,
                            boxShadow: w > 0.65 ? `0 0 6px rgba(0,212,255,${w * 0.5})` : 'none' }} />
                        ))}
                      </div>
                    </div>
                  ))}
                  <div style={{ display: 'flex', gap: 10 }}>
                    <div style={{ width: 105 }} />
                    <div style={{ flex: 1, display: 'flex', justifyContent: 'space-between',
                      fontSize: '9px', color: 'var(--text-tertiary)', fontFamily: 'var(--font-mono)' }}>
                      <span>T-12h</span><span>T-6h</span><span>Now</span>
                    </div>
                  </div>
                  {attData && <div style={{ fontSize: '10px', color: 'var(--emerald)', marginTop: 4 }}>✓ Real TFT data</div>}
                </div>
              )
            })()}
          </div>

          {/* VSN Feature Importance — real SHAP data */}
          <div className="card" style={{ padding: 20 }}>
            <h4 style={{ fontSize: '13px', marginBottom: 14 }}>Feature Importance (SHAP)</h4>
            {shapData ? (
              shapData.map((feat, i) => {
                const imp = feat.importance ?? Math.abs(feat.shap_value ?? 0)
                const maxImp = shapData.reduce((m, f) => Math.max(m, f.importance ?? Math.abs(f.shap_value ?? 0)), 0.01)
                const pct = imp / maxImp
                return (
                  <div key={feat.feature || i} style={{ marginBottom: 10 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', marginBottom: 5 }}>
                      <span style={{ color: 'var(--text-secondary)' }}>{feat.feature?.replace(/_/g,' ') || feat.feature}</span>
                      <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--indigo)' }}>{(imp * 100).toFixed(1)}%</span>
                    </div>
                    <div className="progress-track">
                      <motion.div className="progress-bar" initial={{ width: 0 }} animate={{ width: `${pct * 100}%` }}
                        transition={{ duration: 1.2, delay: i * 0.12 }}
                        style={{ background: 'linear-gradient(90deg, var(--violet), var(--indigo))' }} />
                    </div>
                  </div>
                )
              })
            ) : (
              ['Glucose','Heart Rate','Blood Pressure','Inflammation'].map((f, i) => (
                <div key={f} style={{ marginBottom: 10 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', marginBottom: 5 }}>
                    <span style={{ color: 'var(--text-tertiary)' }}>{f}</span>
                    <span style={{ fontSize: '10px', color: 'var(--text-tertiary)' }}>Loading…</span>
                  </div>
                  <div className="progress-track"><div className="progress-bar" style={{ width: '20%', background: 'var(--border)', animation: 'pulse 1.5s infinite' }} /></div>
                </div>
              ))
            )}
          </div>

          {/* Quick actions */}
          <div className="card" style={{ padding: 16 }}>
            <h4 style={{ fontSize: '13px', marginBottom: 12 }}>Quick Actions</h4>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              <button className="btn btn-primary btn-sm" onClick={() => navigate(`/counterfactual/${id}`)} style={{ justifyContent: 'center' }}>
                Run Counterfactual →
              </button>
              <button className="btn btn-secondary btn-sm" onClick={() => navigate(`/phenotype/${id}`)} style={{ justifyContent: 'center' }}>
                View Phenotype →
              </button>
              <button className="btn btn-secondary btn-sm" onClick={() => navigate(`/genai?patient=${id}`)} style={{ justifyContent: 'center' }}>
                Ask AI About Patient →
              </button>
            </div>
          </div>
        </div>
        </div>
      )}

      {/* PROGRESSION TAB */}
      {tab === 'progression' && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
          {progLoading && <div style={{ textAlign: 'center', padding: 60, color: 'var(--text-tertiary)' }}>Loading 12-month projection…</div>}
          {!progLoading && !progression && (
            <div style={{ textAlign: 'center', padding: 60 }}>
              <button className="btn btn-primary" onClick={fetchProgression}>Load 12-Month Progression</button>
            </div>
          )}
          {progression && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3,1fr)', gap: 12 }}>
                {[
                  { label: 'Baseline Risk', value: `${Math.round((progression.baseline_score||0)*100)}%`, color: 'var(--rose)' },
                  { label: 'Risk Level', value: progression.baseline_risk, color: 'var(--amber)' },
                  { label: 'Confidence', value: progression.confidence_gate?.confidence || '—', color: 'var(--indigo)' },
                ].map(s => (
                  <div key={s.label} className="stat-card" style={{ borderLeft: `3px solid ${s.color}` }}>
                    <div className="stat-label">{s.label}</div>
                    <div className="stat-value" style={{ color: s.color, fontFamily: 'var(--font-mono)', fontSize: '1.4rem' }}>{s.value}</div>
                  </div>
                ))}
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4,1fr)', gap: 12 }}>
                {(progression.timeline || []).map((stage, i) => {
                  const rc = stage.risk_level === 'High' ? 'var(--rose)' : stage.risk_level === 'Medium' ? 'var(--amber)' : 'var(--emerald)'
                  return (
                    <motion.div key={stage.stage} initial={{ y: 12, opacity: 0 }} animate={{ y: 0, opacity: 1 }}
                      transition={{ delay: i * 0.1 }} className="card" style={{ padding: 20, borderTop: `3px solid ${rc}` }}>
                      <div style={{ fontSize: '11px', color: 'var(--text-tertiary)', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: 8 }}>{stage.stage}</div>
                      <div style={{ fontSize: '2rem', fontWeight: 800, color: rc, fontFamily: 'var(--font-mono)', lineHeight: 1 }}>{Math.round((stage.severity_score||0)*100)}%</div>
                      <div style={{ fontSize: '11px', color: rc, marginTop: 4 }}>{stage.risk_level}</div>
                      <div className="divider" style={{ margin: '10px 0' }} />
                      {[['BP',stage.avg_bp,'mmHg'],['HR',stage.avg_hr,'bpm'],['Gluc',stage.avg_glucose,'mg/dL']].map(([l,v,u]) => (
                        <div key={l} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '11px', marginBottom: 4 }}>
                          <span style={{ color: 'var(--text-tertiary)' }}>{l}</span>
                          <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--text-secondary)' }}>{v?.toFixed(0)} <span style={{ fontSize: '9px' }}>{u}</span></span>
                        </div>
                      ))}
                    </motion.div>
                  )
                })}
              </div>
              {progression.confidence_gate?.explanation && (
                <div className="card" style={{ padding: 16, borderLeft: '3px solid var(--indigo)' }}>
                  <p style={{ fontSize: '13px', margin: 0 }}>{progression.confidence_gate.explanation}</p>
                </div>
              )}
            </div>
          )}
        </motion.div>
      )}

      {/* OBSERVATION TAB */}
      {tab === 'observation' && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
          <div style={{ display: 'grid', gridTemplateColumns: '340px 1fr', gap: 20 }}>
            <div className="card" style={{ padding: 24 }}>
              <h3 style={{ fontSize: '14px', marginBottom: 16 }}>Log New Vital Reading</h3>
              {[['blood_pressure','Blood Pressure','mmHg'],['heart_rate','Heart Rate','bpm'],['glucose','Glucose','mg/dL'],['inflammation','Inflammation','U/L']].map(([key,label,unit]) => (
                <div key={key} style={{ marginBottom: 14 }}>
                  <label className="input-label">{label} <span style={{ color: 'var(--text-tertiary)' }}>({unit})</span></label>
                  <input className="input" type="number" value={obsForm[key]}
                    onChange={e => setObsForm(f => ({ ...f, [key]: e.target.value }))}
                    placeholder={`Enter ${label.toLowerCase()}`} />
                </div>
              ))}
              <button className="btn btn-primary" style={{ width: '100%', justifyContent: 'center' }}
                onClick={submitObservation} disabled={obsLoading}>
                {obsLoading ? '⟳ Submitting…' : '✦ Submit Observation'}
              </button>
            </div>
            <div>
              {!obsResult && !obsLoading && (
                <div className="card" style={{ padding: 60, textAlign: 'center', color: 'var(--text-tertiary)' }}>
                  <div style={{ fontSize: 32, opacity: 0.15, marginBottom: 12 }}>🩺</div>
                  Fill in vitals and submit to log a new reading with anomaly detection
                </div>
              )}
              {obsResult && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                  <div className="card" style={{ padding: 20, borderLeft: `3px solid ${obsResult.anomaly_detection?.is_anomaly ? 'var(--rose)' : 'var(--emerald)'}` }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
                      <div className={`status-dot ${obsResult.anomaly_detection?.is_anomaly ? 'critical' : 'stable'}`} />
                      <span style={{ fontWeight: 600, fontSize: '14px' }}>
                        {obsResult.anomaly_detection?.is_anomaly ? 'Anomaly Detected' : 'Normal Reading'}
                      </span>
                      {obsResult.anomaly_detection?.severity && (
                        <span className={`badge badge-${obsResult.anomaly_detection.severity === 'HIGH' ? 'critical' : 'warning'}`}>
                          {obsResult.anomaly_detection.severity}
                        </span>
                      )}
                    </div>
                    <p style={{ fontSize: '13px', margin: 0 }}>{obsResult.anomaly_detection?.message || obsResult.message}</p>
                  </div>
                  {(obsResult.anomaly_detection?.flagged_vitals || []).length > 0 && (
                    <div className="card" style={{ padding: 20 }}>
                      <h4 style={{ fontSize: '13px', marginBottom: 12 }}>Flagged Vitals</h4>
                      {obsResult.anomaly_detection.flagged_vitals.map(f => (
                        <div key={f.vital} style={{ display: 'flex', gap: 16, marginBottom: 8, padding: '8px 12px',
                          background: 'var(--bg-overlay)', borderRadius: 8, fontSize: '12px' }}>
                          <span style={{ fontWeight: 600, color: 'var(--rose)', minWidth: 120 }}>{f.vital}</span>
                          <span>Value: <strong style={{ fontFamily: 'var(--font-mono)' }}>{f.value}</strong></span>
                          <span>Baseline: <strong style={{ fontFamily: 'var(--font-mono)' }}>{f.baseline?.toFixed(1)}</strong></span>
                          <span>Z: <strong style={{ fontFamily: 'var(--font-mono)', color: 'var(--rose)' }}>{f.z_score?.toFixed(2)}</strong></span>
                        </div>
                      ))}
                    </div>
                  )}
                  <div style={{ padding: '8px 14px', background: 'var(--bg-elevated)', borderRadius: 8, fontSize: '12px', color: 'var(--text-tertiary)' }}>
                    Saved at timestep {obsResult.next_timestep} · {obsResult.message}
                  </div>
                </div>
              )}
            </div>
          </div>
        </motion.div>
      )}
    </div>
  )
}
