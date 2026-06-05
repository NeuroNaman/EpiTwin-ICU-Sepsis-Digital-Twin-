import { useState, useEffect, useCallback } from 'react'
import { motion } from 'framer-motion'
import { useStore, API_BASE } from '../store/useStore'

const PATIENT_COLORS = ['#00d4ff', '#a78bfa', '#34d399', '#fbbf24', '#fb923c', '#f472b6', '#60a5fa', '#4ade80']

export default function Compare() {
  const { patients: storePts, token } = useStore()
  const [patients, setPatients]     = useState([])
  const [selected, setSelected]     = useState([])
  const [rankResults, setRankResults] = useState({})
  const [history, setHistory]       = useState([])
  const [loading, setLoading]       = useState(false)
  const [tab, setTab]               = useState('ranking')
  const [treatments, setTreatments] = useState([])
  const [statusMsg, setStatusMsg]   = useState('')

  // Load patient list with REAL risk from progression endpoint
  useEffect(() => {
    if (!token) return
    const loadAll = async () => {
      try {
        const res = await fetch(`${API_BASE}/patient/list`, { headers: { Authorization: `Bearer ${token}` } })
        if (!res.ok) return
        const data = await res.json()
        const raw = (data.patients || []).slice(0, 8)

        // Fetch real baseline risk for each patient from /patient/{id}/progression
        const withRisk = await Promise.all(raw.map(async (p, i) => {
          let risk = 0.5
          try {
            const r2 = await fetch(`${API_BASE}/patient/${p.patient_id}/progression`,
              { headers: { Authorization: `Bearer ${token}` } })
            if (r2.ok) {
              const d2 = await r2.json()
              risk = d2.baseline_score ?? d2.baseline_risk ?? 0.5
            }
          } catch {}
          return {
            id: String(p.patient_id),
            name: p.name || `Patient ${p.patient_id}`,
            risk,
            condition: p.med_condition || '—',
            color: PATIENT_COLORS[i % PATIENT_COLORS.length],
          }
        }))
        setPatients(withRisk)
        setSelected(withRisk.slice(0, 3).map(p => p.id))
      } catch {}
    }
    loadAll()
  }, [token])

  // Load available treatments from backend
  useEffect(() => {
    if (!token) return
    fetch(`${API_BASE}/compare/treatments`, { headers: { Authorization: `Bearer ${token}` } })
      .then(r => r.ok ? r.json() : null)
      .then(d => { if (d?.treatments) setTreatments(d.treatments) })
      .catch(() => {})
  }, [token])

  // Load simulation history
  useEffect(() => {
    if (!token) return
    fetch(`${API_BASE}/compare/history`, { headers: { Authorization: `Bearer ${token}` } })
      .then(r => r.ok ? r.json() : null)
      .then(d => { if (d?.simulations) setHistory(d.simulations.slice(0, 10)) })
      .catch(() => {})
  }, [token])

  // Rank all treatments for selected patients using /compare/ranked
  const runRankAll = useCallback(async () => {
    setLoading(true); setStatusMsg(''); setRankResults({})
    const newResults = {}
    const selectedPts = patients.filter(p => selected.includes(p.id))

    for (const pt of selectedPts) {
      const numId = parseInt(pt.id)
      setStatusMsg(`Analysing ${pt.name}…`)
      try {
        const res = await fetch(`${API_BASE}/compare/ranked`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
          body: JSON.stringify({ patient_id: numId, vitals_history: [] }),
        })
        if (res.ok) {
          newResults[pt.id] = await res.json()
          continue
        }
      } catch {}
      // Fallback: use quick-verdict
      try {
        const res2 = await fetch(`${API_BASE}/compare/quick-verdict`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
          body: JSON.stringify({ patient_id: numId, vitals_history: [] }),
        })
        if (res2.ok) {
          const d = await res2.json()
          newResults[pt.id] = {
            ranked_treatments: [{ treatment: d.recommended_treatment,
              display_name: d.display_name, final_risk_score: d.projected_risk,
              baseline_risk: d.baseline_risk, improvement: d.absolute_improvement }],
            best_treatment: d.recommended_treatment,
            best_display_name: d.display_name,
            months_of_data: 0,
          }
        }
      } catch {}
    }
    setRankResults(newResults)
    setStatusMsg(`Ranked ${selectedPts.length} patient(s)`)
    setLoading(false)
    setTab('ranking')
  }, [patients, selected, token])

  const toggle = (id) => setSelected(s =>
    s.includes(id) ? s.filter(x => x !== id) : s.length < 4 ? [...s, id] : s
  )
  const selectedPts = patients.filter(p => selected.includes(p.id))

  return (
    <div className="page">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 24 }}>
        <div>
          <h1 className="page-title">⊞ Patient Comparison</h1>
          <p className="page-subtitle">Real-time LSTM treatment ranking · Up to 4 patients · Powered by ML</p>
        </div>
        <button className="btn btn-primary btn-sm" onClick={runRankAll}
          disabled={loading || selected.length === 0}>
          {loading ? <><motion.span animate={{ rotate: 360 }} transition={{ duration: 1, repeat: Infinity, ease: 'linear' }}>⟳</motion.span>&nbsp;{statusMsg || 'Ranking…'}</> : '▶ Run LSTM Ranking'}
        </button>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '240px 1fr', gap: 20 }}>
        {/* ── Patient Selector ── */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="card" style={{ padding: 16 }}>
            <h3 style={{ fontSize: '12px', fontWeight: 600, marginBottom: 12, color: 'var(--text-tertiary)',
              textTransform: 'uppercase', letterSpacing: '0.06em' }}>Select Patients (max 4)</h3>
            {patients.length === 0 ? (
              <p style={{ fontSize: '12px', color: 'var(--text-tertiary)', textAlign: 'center', padding: '20px 0' }}>
                Loading patients…
              </p>
            ) : patients.map((pt) => (
              <div key={pt.id} onClick={() => toggle(pt.id)}
                style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '10px',
                  borderRadius: 8, marginBottom: 4, cursor: selected.length >= 4 && !selected.includes(pt.id) ? 'not-allowed' : 'pointer',
                  background: selected.includes(pt.id) ? `${pt.color}15` : 'transparent',
                  border: `1px solid ${selected.includes(pt.id) ? pt.color + '40' : 'transparent'}`,
                  transition: 'all 0.15s', opacity: selected.length >= 4 && !selected.includes(pt.id) ? 0.4 : 1 }}>
                <div style={{ width: 10, height: 10, borderRadius: '50%', flexShrink: 0,
                  background: selected.includes(pt.id) ? pt.color : 'var(--border)' }} />
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontSize: '13px', fontWeight: selected.includes(pt.id) ? 600 : 400,
                    color: 'var(--text-primary)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                    {pt.name}
                  </div>
                  <div style={{ fontSize: '10px', color: 'var(--text-tertiary)', whiteSpace: 'nowrap',
                    overflow: 'hidden', textOverflow: 'ellipsis' }}>{pt.condition}</div>
                </div>
                <div style={{ fontSize: '12px', fontWeight: 700, flexShrink: 0, fontFamily: 'var(--font-mono)',
                  color: pt.risk > 0.6 ? 'var(--rose)' : pt.risk > 0.35 ? 'var(--amber)' : 'var(--emerald)' }}>
                  {Math.round(pt.risk * 100)}%
                </div>
              </div>
            ))}
          </div>

          {/* Available Treatments */}
          {treatments.length > 0 && (
            <div className="card" style={{ padding: 16 }}>
              <h3 style={{ fontSize: '12px', fontWeight: 600, marginBottom: 10, color: 'var(--text-tertiary)',
                textTransform: 'uppercase', letterSpacing: '0.06em' }}>Available Treatments</h3>
              {treatments.map(tx => (
                <div key={tx.key} style={{ fontSize: '12px', color: 'var(--text-secondary)',
                  padding: '6px 0', borderBottom: '1px solid var(--border-muted)' }}>
                  {tx.name}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* ── Main content ── */}
        <div>
          {/* Tabs */}
          <div style={{ display: 'flex', gap: 4, marginBottom: 16, borderBottom: '1px solid var(--border-muted)' }}>
            {['ranking', 'baseline', 'history'].map(t => (
              <button key={t} onClick={() => setTab(t)}
                style={{ padding: '8px 16px', background: 'none', border: 'none', cursor: 'pointer',
                  fontSize: '13px', textTransform: 'capitalize',
                  color: tab === t ? 'var(--indigo)' : 'var(--text-tertiary)',
                  fontWeight: tab === t ? 600 : 400,
                  borderBottom: `2px solid ${tab === t ? 'var(--indigo)' : 'transparent'}`,
                  marginBottom: '-1px' }}>
                {t === 'baseline' ? 'Baseline Risk' : t}
              </button>
            ))}
          </div>

          {/* ── Ranking Tab — REAL LSTM data ── */}
          {tab === 'ranking' && (
            <div className="card" style={{ padding: 0 }}>
              {Object.keys(rankResults).length === 0 ? (
                <div style={{ textAlign: 'center', padding: '60px 0', color: 'var(--text-tertiary)', fontSize: '14px' }}>
                  <div style={{ fontSize: 32, opacity: 0.15, marginBottom: 12 }}>▶</div>
                  Click <strong style={{ color: 'var(--indigo)' }}>Run LSTM Ranking</strong> to get real treatment recommendations
                </div>
              ) : (
                <div>
                  {selectedPts.map(pt => {
                    const r = rankResults[pt.id]
                    if (!r) return null
                    const ranked = r.ranked_treatments || []
                    return (
                      <div key={pt.id} style={{ padding: '20px 24px', borderBottom: '1px solid var(--border-muted)' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 14 }}>
                          <div style={{ width: 10, height: 10, borderRadius: '50%', background: pt.color }} />
                          <strong style={{ fontSize: '14px', color: 'var(--text-primary)' }}>{pt.name}</strong>
                          <span style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>{pt.condition}</span>
                          <span className="badge badge-indigo" style={{ marginLeft: 'auto', fontSize: '11px' }}>
                            Best: {r.best_display_name || r.best_treatment}
                          </span>
                        </div>
                        {ranked.length > 0 ? (
                          <div style={{ display: 'grid', gridTemplateColumns: `repeat(${Math.min(ranked.length, 4)}, 1fr)`, gap: 10 }}>
                            {ranked.slice(0, 4).map((tx, i) => (
                              <div key={tx.treatment} style={{ padding: '12px 14px', borderRadius: 8,
                                background: i === 0 ? 'var(--indigo-dim)' : 'var(--bg-overlay)',
                                border: `1px solid ${i === 0 ? 'rgba(129,140,248,0.3)' : 'var(--border-muted)'}` }}>
                                <div style={{ fontSize: '11px', color: i === 0 ? 'var(--indigo)' : 'var(--text-tertiary)',
                                  fontWeight: 600, marginBottom: 6 }}>
                                  #{i + 1} {i === 0 ? '★ Best' : ''}
                                </div>
                                <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--text-primary)', marginBottom: 6 }}>
                                  {tx.display_name || tx.treatment}
                                </div>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '18px', fontWeight: 800,
                                  color: i === 0 ? 'var(--emerald)' : 'var(--text-secondary)' }}>
                                  {Math.round((tx.final_risk_score || 0) * 100)}%
                                </div>
                                <div style={{ fontSize: '10px', color: 'var(--text-tertiary)', marginTop: 2 }}>
                                  projected risk
                                </div>
                                {tx.improvement != null && (
                                  <div style={{ fontSize: '11px', color: 'var(--emerald)', marginTop: 4,
                                    fontFamily: 'var(--font-mono)' }}>
                                    ↓ {Math.round((tx.improvement || 0) * 100)}% reduction
                                  </div>
                                )}
                              </div>
                            ))}
                          </div>
                        ) : (
                          <div style={{ fontSize: '13px', color: 'var(--text-tertiary)' }}>
                            Best: {r.best_display_name} · Risk: {Math.round((r.ranked_treatments?.[0]?.final_risk_score || 0)*100)}%
                          </div>
                        )}
                      </div>
                    )
                  })}
                </div>
              )}
            </div>
          )}

          {/* ── Baseline Risk Tab — REAL from progression ── */}
          {tab === 'baseline' && (
            <div className="card" style={{ padding: 24 }}>
              <h3 style={{ fontSize: '14px', marginBottom: 20 }}>Baseline Sepsis Risk — LSTM Model</h3>
              {patients.length === 0 ? (
                <p style={{ color: 'var(--text-tertiary)', fontSize: '14px' }}>Loading…</p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                  {patients.map(pt => (
                    <div key={pt.id} style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                      <div style={{ width: 10, height: 10, borderRadius: '50%', background: pt.color, flexShrink: 0 }} />
                      <div style={{ width: 160, fontSize: '13px', color: 'var(--text-primary)', flexShrink: 0 }}>
                        {pt.name}
                      </div>
                      <div style={{ flex: 1, height: 8, background: 'var(--bg-overlay)', borderRadius: 4, overflow: 'hidden' }}>
                        <motion.div initial={{ width: 0 }} animate={{ width: `${pt.risk * 100}%` }}
                          transition={{ duration: 1.2, ease: 'easeOut' }}
                          style={{ height: '100%', borderRadius: 4, background: pt.color,
                            boxShadow: selected.includes(pt.id) ? `0 0 8px ${pt.color}` : 'none' }} />
                      </div>
                      <div style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, width: 44, textAlign: 'right', flexShrink: 0,
                        color: pt.risk > 0.6 ? 'var(--rose)' : pt.risk > 0.35 ? 'var(--amber)' : 'var(--emerald)', fontSize: '13px' }}>
                        {Math.round(pt.risk * 100)}%
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* ── History Tab ── */}
          {tab === 'history' && (
            <div className="card" style={{ padding: 0 }}>
              {history.length === 0 ? (
                <div style={{ textAlign: 'center', padding: '60px 0', color: 'var(--text-tertiary)', fontSize: '14px' }}>
                  No simulation history yet. Run a comparison to save results.
                </div>
              ) : (
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Patient ID</th>
                      <th>Best Treatment</th>
                      <th>Baseline Risk</th>
                      <th>Projected Risk</th>
                      <th>Improvement</th>
                      <th>Timestamp</th>
                    </tr>
                  </thead>
                  <tbody>
                    {history.map((h, i) => (
                      <tr key={i}>
                        <td style={{ fontFamily: 'var(--font-mono)' }}>{h.patient_id}</td>
                        <td style={{ fontWeight: 500 }}>{h.display_name || h.best_treatment}</td>
                        <td style={{ fontFamily: 'var(--font-mono)', color: 'var(--rose)', fontWeight: 600 }}>
                          {Math.round((h.baseline_severity || 0) * 100)}%
                        </td>
                        <td style={{ fontFamily: 'var(--font-mono)', color: 'var(--emerald)', fontWeight: 600 }}>
                          {Math.round((h.projected_severity || 0) * 100)}%
                        </td>
                        <td style={{ fontFamily: 'var(--font-mono)', color: 'var(--indigo)', fontWeight: 600 }}>
                          {Math.round((h.improvement || 0) * 100)}%
                        </td>
                        <td style={{ color: 'var(--text-tertiary)', fontSize: '12px' }}>
                          {h.timestamp ? new Date(h.timestamp).toLocaleString() : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
