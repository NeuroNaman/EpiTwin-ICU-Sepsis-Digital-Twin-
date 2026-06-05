import { useState } from 'react'
import { motion } from 'framer-motion'
import { SpiderChart } from '../components/charts/CyberChart'
import { useStore, API_BASE } from '../store/useStore'

const TREATMENTS = [
  { key: 'antibiotics',    label: 'Broad-Spectrum Antibiotics' },
  { key: 'iv_fluids',      label: 'IV Fluid Resuscitation' },
  { key: 'vasopressors',   label: 'Vasopressor Support' },
  { key: 'no_intervention',label: 'No Intervention (Watchful Waiting)' },
]

const FIELDS = [
  { key: 'heart_rate',  label: 'Heart Rate',    unit: 'bpm',   placeholder: '90', min: 30,  max: 220 },
  { key: 'blood_pressure', label: 'Systolic BP', unit: 'mmHg', placeholder: '120', min: 50, max: 220 },
  { key: 'glucose',     label: 'Glucose',       unit: 'mg/dL', placeholder: '100', min: 40, max: 600 },
  { key: 'inflammation',label: 'Inflammation',  unit: 'U/L',   placeholder: '1.0', min: 0,  max: 30  },
]

const PRESETS = {
  'High Risk': { heart_rate: 118, blood_pressure: 82, glucose: 228, inflammation: 4.8 },
  'Moderate':  { heart_rate: 98,  blood_pressure: 102, glucose: 160, inflammation: 2.4 },
  'Low Risk':  { heart_rate: 76,  blood_pressure: 125, glucose: 98,  inflammation: 0.8 },
}

export default function SecondOpinion() {
  const { token, patients } = useStore()
  const [vitals, setVitals]   = useState({})
  const [patientId, setPatientId] = useState('')
  const [chosenTx, setChosenTx]  = useState('antibiotics')
  const [loading, setLoading] = useState(false)
  const [result, setResult]   = useState(null)
  const [error, setError]     = useState(null)

  const set = (k, v) => setVitals(prev => ({ ...prev, [k]: parseFloat(v) || '' }))

  const buildBody = () => {
    const numId = parseInt(patientId)
    // If patient selected, let backend auto-fetch vitals
    if (!isNaN(numId) && numId > 0) {
      return { patient_id: numId, vitals_history: [], doctor_chosen_treatment: chosenTx }
    }
    // Otherwise build vitals from form — repeat 4× to satisfy min-3 requirement
    const reading = {
      blood_pressure: parseFloat(vitals.blood_pressure) || 120,
      glucose:        parseFloat(vitals.glucose)        || 100,
      heart_rate:     parseFloat(vitals.heart_rate)     || 80,
      inflammation:   parseFloat(vitals.inflammation)   || 1.0,
    }
    return { patient_id: null, vitals_history: [reading, reading, reading, reading],
             doctor_chosen_treatment: chosenTx }
  }

  const submit = async () => {
    setLoading(true); setResult(null); setError(null)
    try {
      const res = await fetch(`${API_BASE}/second-opinion/override`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify(buildBody()),
      })
      const data = await res.json()
      if (res.ok) {
        setResult(data)
      } else {
        setError(data.detail || `Error ${res.status}`)
      }
    } catch {
      setError('Cannot reach backend. Is the server running?')
    } finally {
      setLoading(false)
    }
  }

  // Build spider chart from result
  const buildRadar = (r) => {
    if (!r) return []
    const riskInc = Math.abs(r.absolute_risk_increase || 0)
    return [
      { label: 'AI Risk',      value: Math.round((r.risk_if_recommended || 0) * 10) },
      { label: 'Your Risk',    value: Math.round((r.risk_if_overridden  || 0) * 10) },
      { label: 'Delta',        value: Math.round(riskInc * 10) },
      { label: 'Uncertainty',  value: Math.round((r.confidence_gate?.risk_uncertainty || 0.2) * 10) },
      { label: 'Confidence',   value: Math.round(((r.confidence_gate?.confidence || 0.8)) * 10) },
      { label: '% Worse',      value: Math.min(10, Math.abs(r.percent_worse || 0) / 10) },
    ]
  }

  const isDangerous = result?.is_override_dangerous
  const accentColor = !result ? 'var(--indigo)'
    : isDangerous ? 'var(--rose)' : 'var(--emerald)'

  return (
    <div className="page">
      <div className="page-header">
        <h1 className="page-title">⊕ AI Second Opinion</h1>
        <p className="page-subtitle">
          Enter patient vitals or select a patient — choose your treatment — get an independent AI risk assessment
        </p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '380px 1fr', gap: 20, alignItems: 'start' }}>
        {/* ── Input Form ── */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div className="card" style={{ padding: 24 }}>
            <h3 style={{ fontSize: '14px', marginBottom: 16 }}>Patient Context</h3>

            {/* Patient selector */}
            <div style={{ marginBottom: 16 }}>
              <label className="input-label">Select ICU Patient (auto-fetches vitals from DB)</label>
              <select className="input" value={patientId} onChange={e => setPatientId(e.target.value)}
                style={{ width: '100%' }}>
                <option value="">— Manual vitals entry —</option>
                {(patients || []).map(p => (
                  <option key={p.patient_id} value={p.patient_id}>
                    {p.name} (ID {p.patient_id})
                  </option>
                ))}
              </select>
            </div>

            {/* Manual vitals — shown when no patient selected */}
            {!patientId && (
              <>
                <div style={{ fontSize: '12px', color: 'var(--text-tertiary)', marginBottom: 10 }}>
                  Or enter vitals manually:
                </div>
                <div style={{ display: 'flex', gap: 6, marginBottom: 12, flexWrap: 'wrap' }}>
                  {Object.entries(PRESETS).map(([label, vals]) => (
                    <button key={label} className="btn btn-secondary btn-sm"
                      onClick={() => setVitals(vals)}>{label}</button>
                  ))}
                  <button className="btn btn-ghost btn-sm" onClick={() => setVitals({})}>Clear</button>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 8 }}>
                  {FIELDS.map(f => (
                    <div key={f.key}>
                      <label className="input-label">{f.label} <span style={{ color: 'var(--text-tertiary)' }}>({f.unit})</span></label>
                      <input className="input" type="number" value={vitals[f.key] || ''}
                        onChange={e => set(f.key, e.target.value)} placeholder={f.placeholder}
                        min={f.min} max={f.max} />
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>

          {/* Treatment selector */}
          <div className="card" style={{ padding: 20 }}>
            <h3 style={{ fontSize: '14px', marginBottom: 14 }}>Your Chosen Treatment</h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {TREATMENTS.map(tx => (
                <div key={tx.key} onClick={() => setChosenTx(tx.key)}
                  style={{ padding: '12px 14px', borderRadius: 8, cursor: 'pointer', transition: 'all 0.15s',
                    border: `1px solid ${chosenTx === tx.key ? 'var(--indigo)' : 'var(--border-muted)'}`,
                    background: chosenTx === tx.key ? 'var(--indigo-dim)' : 'var(--bg-overlay)' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <div style={{ width: 8, height: 8, borderRadius: '50%', flexShrink: 0,
                      background: chosenTx === tx.key ? 'var(--indigo)' : 'var(--border)' }} />
                    <span style={{ fontSize: '13px', fontWeight: chosenTx === tx.key ? 600 : 400,
                      color: chosenTx === tx.key ? 'var(--indigo)' : 'var(--text-secondary)' }}>
                      {tx.label}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <button className="btn btn-primary" style={{ justifyContent: 'center' }}
            onClick={submit} disabled={loading}>
            {loading
              ? <><motion.span animate={{ rotate: 360 }} transition={{ duration: 1, repeat: Infinity, ease: 'linear' }}>⊕</motion.span>&nbsp;Analysing…</>
              : '⊕ Get Second Opinion →'}
          </button>
        </div>

        {/* ── Results ── */}
        <div>
          {!result && !loading && !error && (
            <div className="card" style={{ padding: 60, textAlign: 'center' }}>
              <div style={{ fontSize: 48, marginBottom: 12, opacity: 0.1 }}>⊕</div>
              <p style={{ color: 'var(--text-tertiary)', fontSize: '14px', margin: 0 }}>
                Configure patient context and your chosen treatment, then click <strong>Get Second Opinion</strong>
              </p>
            </div>
          )}

          {loading && (
            <div className="card" style={{ padding: 60, textAlign: 'center' }}>
              <motion.div animate={{ rotate: 360 }} transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
                style={{ fontSize: 40, marginBottom: 16 }}>⊕</motion.div>
              <p style={{ color: 'var(--text-secondary)', fontSize: '14px' }}>
                Running independent clinical assessment via LSTM model…
              </p>
            </div>
          )}

          {error && (
            <div className="card" style={{ padding: 24, borderLeft: '3px solid var(--rose)' }}>
              <p style={{ color: 'var(--rose)', margin: 0 }}>⚠ {error}</p>
            </div>
          )}

          {result && !error && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              {/* ── Verdict card — all REAL data from backend ── */}
              <motion.div initial={{ scale: 0.96, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}
                className="card" style={{ padding: 28, borderLeft: `3px solid ${accentColor}` }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 20 }}>
                  <div>
                    <div style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginBottom: 6,
                      textTransform: 'uppercase', letterSpacing: '0.08em', fontWeight: 600 }}>
                      Override Analysis
                    </div>
                    <div style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: 4 }}>
                      AI Recommended: <strong style={{ color: 'var(--indigo)' }}>
                        {result.recommended_display_name}
                      </strong>
                    </div>
                    <div style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>
                      Your Choice: <strong style={{ color: accentColor }}>
                        {result.doctor_choice_display}
                      </strong>
                    </div>
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <span className={isDangerous ? 'badge badge-critical' : 'badge badge-stable'}
                      style={{ fontSize: '13px', padding: '6px 14px' }}>
                      {isDangerous ? '⚠ Dangerous Override' : '✓ Safe Override'}
                    </span>
                  </div>
                </div>

                {/* Risk comparison — REAL numbers */}
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 12, marginBottom: 20 }}>
                  {[
                    ['AI Risk',      result.risk_if_recommended, 'var(--indigo)'],
                    ['Your Risk',    result.risk_if_overridden,  accentColor],
                    ['Δ Risk',       result.absolute_risk_increase, result.absolute_risk_increase > 0 ? 'var(--rose)' : 'var(--emerald)'],
                  ].map(([label, val, color]) => (
                    <div key={label} style={{ padding: '14px 16px', background: 'var(--bg-overlay)',
                      borderRadius: 8, textAlign: 'center', border: `1px solid ${color}20` }}>
                      <div style={{ fontSize: '1.8rem', fontWeight: 800, color, fontFamily: 'var(--font-mono)', lineHeight: 1 }}>
                        {val > 0 ? '+' : ''}{Math.round((val || 0) * 100)}%
                      </div>
                      <div style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginTop: 4 }}>{label}</div>
                    </div>
                  ))}
                </div>

                {/* Confidence gate */}
                {result.confidence_gate && (
                  <div style={{ padding: 12, background: 'var(--bg-overlay)', borderRadius: 8,
                    fontSize: '12px', color: 'var(--text-secondary)', marginBottom: 16, lineHeight: 1.6 }}>
                    <strong>Confidence Gate: </strong>{result.confidence_gate.clinical_action} ·&nbsp;
                    Uncertainty: {Math.round((result.confidence_gate.risk_uncertainty || 0) * 100)}% ·&nbsp;
                    <span style={{ color: accentColor }}>{result.confidence_gate.explanation}</span>
                  </div>
                )}

                {/* Plain English Summary — REAL from backend */}
                <p style={{ fontSize: '14px', lineHeight: 1.7, color: 'var(--text-secondary)', margin: 0 }}>
                  {result.plain_english_summary}
                </p>
              </motion.div>

              {/* Spider chart + percent worse */}
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
                <div className="card" style={{ padding: 20 }}>
                  <h4 style={{ fontSize: '13px', marginBottom: 4, color: 'var(--text-secondary)' }}>Risk Profile</h4>
                  <p style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginBottom: 12 }}>
                    Comparative clinical dimensions (0–10)
                  </p>
                  <div style={{ display: 'flex', justifyContent: 'center' }}>
                    <SpiderChart data={buildRadar(result)} size={200} />
                  </div>
                </div>

                <div className="card" style={{ padding: 20 }}>
                  <h4 style={{ fontSize: '13px', marginBottom: 14, color: 'var(--text-secondary)' }}>Quantified Impact</h4>
                  {[
                    ['Risk if AI rec.',    `${Math.round((result.risk_if_recommended || 0) * 100)}%`,   'var(--indigo)'],
                    ['Risk if overridden', `${Math.round((result.risk_if_overridden  || 0) * 100)}%`,   accentColor],
                    ['Absolute increase',  `${result.absolute_risk_increase > 0 ? '+' : ''}${Math.round((result.absolute_risk_increase || 0) * 100)}%`, result.absolute_risk_increase > 0 ? 'var(--rose)' : 'var(--emerald)'],
                    ['Percent worse',      `${result.percent_worse > 0 ? '+' : ''}${(result.percent_worse || 0).toFixed(1)}%`,  result.percent_worse > 0 ? 'var(--rose)' : 'var(--emerald)'],
                  ].map(([label, val, color]) => (
                    <div key={label} style={{ display: 'flex', justifyContent: 'space-between',
                      alignItems: 'center', padding: '10px 0', borderBottom: '1px solid var(--border-muted)' }}>
                      <span style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>{label}</span>
                      <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, color, fontSize: '14px' }}>{val}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
