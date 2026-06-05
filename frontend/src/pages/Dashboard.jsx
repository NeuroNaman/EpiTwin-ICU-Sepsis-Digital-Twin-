import { useEffect, useState, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { useStore, API_BASE } from '../store/useStore'
import { MiniTwin } from '../components/three/DigitalTwin'
import { WaveformChart } from '../components/charts/CyberChart'

const RISK_COLOR = r => r >= 0.7 ? 'var(--rose)' : r >= 0.45 ? 'var(--amber)' : 'var(--emerald)'
const RISK_CLASS = r => r >= 0.7 ? 'critical' : r >= 0.45 ? 'warning' : 'stable'
const RISK_LABEL = r => r >= 0.7 ? 'Critical' : r >= 0.45 ? 'Warning' : 'Stable'
const PHENOTYPE_LABELS = {
  alpha: 'α Hyperinflam.', beta: 'β Adaptive',
  gamma: 'γ Renal/Hepatic', delta: 'δ Coagulopathic',
}

function RiskArc({ risk }) {
  const color = RISK_COLOR(risk)
  const r = 36, cx = 44, cy = 44, circ = Math.PI * r
  const dash = risk * circ
  return (
    <svg width="88" height="56" viewBox="0 0 88 56">
      <path d={`M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}`}
        fill="none" stroke="var(--bg-overlay)" strokeWidth="7" strokeLinecap="round" />
      <path d={`M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}`}
        fill="none" stroke={color} strokeWidth="7" strokeLinecap="round"
        strokeDasharray={`${dash} ${circ}`}
        style={{ filter: `drop-shadow(0 0 6px ${color})`, transition: 'stroke-dasharray 1s' }} />
      <text x={cx} y={cy - 4} textAnchor="middle" fill={color}
        fontSize="15" fontWeight="700" fontFamily="var(--font-mono)">{Math.round(risk * 100)}%</text>
      <text x={cx} y={cy + 10} textAnchor="middle" fill="var(--text-tertiary)" fontSize="9" fontFamily="var(--font-sans)">RISK</text>
    </svg>
  )
}

// PatientCard receives real risk + vitals from parent
function PatientCard({ patient, index, riskData }) {
  const navigate = useNavigate()
  const pid = patient.patient_id

  // Use real risk from progression API if available, else neutral default
  const risk = riskData?.baseline_score ?? riskData?.risk ?? 0.5
  const riskColor = RISK_COLOR(risk)
  const phenotype = riskData?.phenotype || null

  // Real vitals from patient list API
  const vitals = patient.latest_vitals || {}
  const hrHistory = (patient.vital_series || []).map(v => ({ v: v.heart_rate || 90 }))

  return (
    <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: index * 0.04 }}
      onClick={() => navigate(`/patient/${pid}`)}
      className="card" style={{
        cursor: 'pointer', transition: 'all 0.2s',
        borderTop: `2px solid ${riskColor}`,
        padding: 0, overflow: 'hidden',
      }}
      whileHover={{ y: -3, boxShadow: `0 8px 24px rgba(0,0,0,0.4), 0 0 0 1px ${riskColor}30` }}>

      <div style={{ padding: '16px' }}>
        {/* Header */}
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: 14 }}>
          <div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '11px', color: 'var(--text-tertiary)', marginBottom: 2 }}>
              ID {pid}
            </div>
            <div style={{ fontSize: '14px', fontWeight: 600 }}>{patient.name || `Patient ${pid}`}</div>
            {patient.med_condition && (
              <div style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginTop: 2 }}>
                {patient.med_condition}
              </div>
            )}
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 4 }}>
            <span className={`badge badge-${RISK_CLASS(risk)}`}>
              <div className={`status-dot ${RISK_CLASS(risk)}`} style={{ width: 5, height: 5 }} />
              {RISK_LABEL(risk)}
            </span>
            {phenotype && (
              <span className="badge badge-indigo" style={{ fontSize: '10px' }}>
                {PHENOTYPE_LABELS[phenotype] || phenotype}
              </span>
            )}
          </div>
        </div>

        {/* Risk arc + mini twin */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
          <RiskArc risk={risk} />
          <MiniTwin risk={risk} size={80} />
        </div>

        {/* HR sparkline from real vitals */}
        {hrHistory.length > 0 && (
          <div style={{ marginBottom: 12 }}>
            <WaveformChart data={hrHistory.slice(-16)} color={riskColor} height={36} />
          </div>
        )}

        {/* Vitals grid — real values from DB */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
          {[
            { l: 'HR',     v: vitals.heart_rate      ? `${vitals.heart_rate} bpm`    : '—' },
            { l: 'BP',     v: vitals.blood_pressure   ? `${vitals.blood_pressure} mmHg` : '—' },
            { l: 'Glucose',v: vitals.glucose          ? `${vitals.glucose} mg/dL`      : '—' },
            { l: 'Inflam', v: vitals.inflammation     ? `${vitals.inflammation} U/L`   : '—' },
          ].map(v => (
            <div key={v.l} style={{ padding: '6px 8px', background: 'rgba(0,212,255,0.04)',
              border: '1px solid rgba(0,212,255,0.08)', borderRadius: 'var(--r-sm)',
              display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '10px', color: 'var(--text-tertiary)', fontWeight: 600, textTransform: 'uppercase' }}>{v.l}</span>
              <span style={{ fontSize: '12px', fontFamily: 'var(--font-mono)', color: 'var(--text-primary)' }}>{v.v}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Footer actions */}
      <div style={{ padding: '10px 16px', borderTop: '1px solid var(--border-muted)',
        display: 'flex', gap: 8, background: 'var(--bg-overlay)' }}>
        <button className="btn btn-ghost btn-sm" style={{ flex: 1, justifyContent: 'center' }}
          onClick={e => { e.stopPropagation(); navigate(`/patient/${pid}`) }}>Twin</button>
        <button className="btn btn-ghost btn-sm" style={{ flex: 1, justifyContent: 'center' }}
          onClick={e => { e.stopPropagation(); navigate(`/counterfactual/${pid}`) }}>Simulate</button>
        <button className="btn btn-ghost btn-sm" style={{ flex: 1, justifyContent: 'center' }}
          onClick={e => { e.stopPropagation(); navigate(`/phenotype/${pid}`) }}>Phenotype</button>
      </div>
    </motion.div>
  )
}

export default function Dashboard() {
  const { patients, fetchPatients, alerts } = useStore()
  const navigate = useNavigate()
  const { token } = useStore()
  const [filter, setFilter] = useState('all')
  const [riskMap, setRiskMap] = useState({})   // patient_id -> {baseline_score, phenotype}
  const [loadingRisk, setLoadingRisk] = useState(false)

  useEffect(() => { fetchPatients() }, [])

  // Load real risk scores for all patients from LSTM progression endpoint
  const loadRiskScores = useCallback(async (pts) => {
    if (!token || !pts.length) return
    setLoadingRisk(true)
    const map = {}
    await Promise.all(pts.slice(0, 12).map(async p => {
      try {
        // Parallel: progression (risk) + phenotype classify
        const [r1, r2] = await Promise.all([
          fetch(`${API_BASE}/patient/${p.patient_id}/progression`,
            { headers: { Authorization: `Bearer ${token}` } }),
          fetch(`${API_BASE}/phenotype/patient/${p.patient_id}/classify`, {
            method: 'POST',
            headers: { Authorization: `Bearer ${token}` },
          }),
        ])
        const prog   = r1.ok ? await r1.json() : {}
        const pheno  = r2.ok ? await r2.json() : {}
        map[p.patient_id] = {
          baseline_score: prog.baseline_score ?? 0.5,
          phenotype: pheno.phenotype ?? null,
        }
      } catch {
        map[p.patient_id] = { baseline_score: 0.5, phenotype: null }
      }
    }))
    setRiskMap(map)
    setLoadingRisk(false)
  }, [token])

  useEffect(() => {
    if (patients.length > 0) loadRiskScores(patients)
  }, [patients, loadRiskScores])

  const display = patients.length > 0 ? patients.slice(0, 12) : []

  // Compute real summary counts from riskMap
  const riskValues  = Object.values(riskMap).map(r => r.baseline_score)
  const criticalCnt = riskValues.filter(r => r >= 0.7).length
  const warningCnt  = riskValues.filter(r => r >= 0.45 && r < 0.7).length
  const stableCnt   = riskValues.filter(r => r < 0.45).length

  // Filter patients by risk level
  const filtered = display.filter(p => {
    if (filter === 'all') return true
    const risk = riskMap[p.patient_id]?.baseline_score ?? 0.5
    if (filter === 'critical') return risk >= 0.7
    if (filter === 'warning')  return risk >= 0.45 && risk < 0.7
    if (filter === 'stable')   return risk < 0.45
    return true
  })

  return (
    <div className="page" style={{ minHeight: '100vh' }}>
      {/* Page header */}
      <div className="page-header" style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}>
        <div>
          <h1 className="page-title">Command Center</h1>
          <p className="page-subtitle">
            {display.length} patients monitored · NovaTwin AI active
            {loadingRisk && <span style={{ color: 'var(--indigo)', marginLeft: 8, fontSize: '12px' }}>⟳ Loading risk scores…</span>}
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <button className="btn btn-secondary btn-sm" onClick={() => navigate('/insights')}>AI Insights</button>
          <button className="btn btn-secondary btn-sm" onClick={() => navigate('/compare')}>Compare</button>
          <button className="btn btn-primary btn-sm" onClick={() => { fetchPatients(); if (patients.length > 0) loadRiskScores(patients) }}>↺ Refresh</button>
        </div>
      </div>

      {/* Summary stats — real counts from LSTM risk scores */}
      <div className="grid-4" style={{ marginBottom: 24 }}>
        {[
          { label: 'Critical', value: criticalCnt || (loadingRisk ? '…' : 0), color: 'var(--rose)', bg: 'var(--rose-dim)' },
          { label: 'Warning',  value: warningCnt  || (loadingRisk ? '…' : 0), color: 'var(--amber)', bg: 'var(--amber-dim)' },
          { label: 'Stable',   value: stableCnt   || (loadingRisk ? '…' : 0), color: 'var(--emerald)', bg: 'var(--emerald-dim)' },
          { label: 'Alerts',   value: alerts.length, color: 'var(--indigo)', bg: 'var(--indigo-dim)' },
        ].map(s => (
          <div key={s.label} className="stat-card" style={{ borderLeft: `3px solid ${s.color}` }}>
            <div className="stat-label">{s.label}</div>
            <div className="stat-value" style={{ color: s.color }}>{s.value}</div>
          </div>
        ))}
      </div>

      {/* Filter chips */}
      <div style={{ display: 'flex', gap: 8, marginBottom: 20 }}>
        {['all','critical','warning','stable'].map(f => (
          <button key={f} onClick={() => setFilter(f)}
            className="btn btn-sm" style={{
              background: filter === f ? 'var(--indigo-dim)' : 'transparent',
              border: `1px solid ${filter === f ? 'rgba(129,140,248,0.3)' : 'var(--border)'}`,
              color: filter === f ? 'var(--indigo)' : 'var(--text-secondary)',
              textTransform: 'capitalize'
            }}>{f}</button>
        ))}
      </div>

      {/* Patient grid + alert sidebar */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 280px', gap: 20, alignItems: 'start' }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))', gap: 14 }}>
          {filtered.length === 0 && !loadingRisk && (
            <div style={{ gridColumn: '1/-1', textAlign: 'center', padding: '60px 0', color: 'var(--text-tertiary)', fontSize: '14px' }}>
              {display.length === 0 ? 'Loading patients…' : `No ${filter} patients`}
            </div>
          )}
          {filtered.map((p, i) => (
            <PatientCard key={p.patient_id} patient={p} index={i} riskData={riskMap[p.patient_id]} />
          ))}
        </div>

        {/* Alert panel */}
        <div className="card" style={{ position: 'sticky', top: 20 }}>
          <div className="card-header">
            <span style={{ fontSize: '13px', fontWeight: 600 }}>Live Alerts</span>
            {alerts.length > 0 && <span className="badge badge-critical">{alerts.length}</span>}
          </div>
          <div className="card-body" style={{ padding: 0 }}>
            {alerts.length === 0 ? (
              <div style={{ padding: '32px 20px', textAlign: 'center', color: 'var(--text-tertiary)', fontSize: '13px' }}>
                <div style={{ fontSize: 28, marginBottom: 8, opacity: 0.3 }}>◉</div>
                No active alerts.<br />System nominal.
              </div>
            ) : (
              <div style={{ maxHeight: 400, overflowY: 'auto' }}>
                {alerts.map(a => (
                  <div key={a.id} style={{ padding: '12px 16px', borderBottom: '1px solid var(--border-muted)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '12px', color: 'var(--rose)', fontWeight: 600 }}>{a.patient_id}</span>
                      <span style={{ fontSize: '11px', color: 'var(--text-tertiary)' }}>{new Date(a.ts).toLocaleTimeString()}</span>
                    </div>
                    <p style={{ fontSize: '12px', margin: 0, lineHeight: 1.5 }}>{a.message || 'High sepsis risk'}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
