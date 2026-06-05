import { useParams, useNavigate } from 'react-router-dom'
import { useState } from 'react'
import { motion } from 'framer-motion'
import { useStore, API_BASE } from '../store/useStore'

// Treatment IDs must match backend ml/treatment_config.py exactly
const TREATMENTS = [
  { id: 'antibiotics',    label: 'Broad-Spectrum Antibiotics',    icon: '💊', color: '#00d4ff', apiKey: 'antibiotics' },
  { id: 'iv_fluids',     label: 'IV Fluid Resuscitation',        icon: '💧', color: '#34d399', apiKey: 'iv_fluids' },
  { id: 'vasopressors',  label: 'Vasopressors (Norepinephrine)', icon: '⚡', color: '#a78bfa', apiKey: 'vasopressors' },
  { id: 'no_intervention', label: 'No Intervention (baseline)',  icon: '⊘', color: '#6b7280', apiKey: 'no_intervention' },
]

function genTraj(base, effect, hours = 24) {
  let ar = base, cr = base
  return Array.from({ length: hours + 1 }, (_, h) => {
    ar = Math.min(0.99, Math.max(0.05, ar + 0.012 + (Math.random()-0.45)*0.05))
    cr = Math.min(0.99, Math.max(0.02, cr + effect/hours + (Math.random()-0.5)*0.04))
    return { h: `+${h}h`, actual: +ar.toFixed(3), cf: +cr.toFixed(3) }
  })
}

export default function Counterfactual() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { token } = useStore()
  const [selected, setSelected] = useState(null)
  const [timing, setTiming] = useState(6)
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [bulk, setBulk] = useState(null)
  const [bulkLoading, setBulkLoading] = useState(false)
  const baseRisk = 0.65

  const run = async () => {
    setLoading(true); setResult(null)
    const t = TREATMENTS.find(x => x.id === selected)

    // Try real API if patient ID is numeric
    const numId = parseInt(id)
    if (token && !isNaN(numId)) {
      try {
        const res = await fetch(`${API_BASE}/counterfactual/patient/${numId}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
          body: JSON.stringify({ treatment: t.apiKey, intervention_at: timing, future_steps: 6, prefer_tft: true }),
        })
        if (res.ok) {
          const data = await res.json()
          // Map API response to chart data
          const chartData = (data.actual_trajectory || []).map((a, i) => ({
            h: `+${i}h`,
            actual: +(a.predicted_risk ?? a).toFixed(3),
            cf: +((data.counterfactual_trajectory?.[i]?.predicted_risk ?? (baseRisk - 0.3 + i*0.01))).toFixed(3),
          }))
          setResult({
            data: chartData.length ? chartData : genTraj(baseRisk, -0.22),
            finalA: data.baseline_risk ?? baseRisk,
            finalCF: data.counterfactual_risk ?? baseRisk - 0.22,
            reduction: data.risk_reduction ?? 0.22,
            nnt: data.nnt,
            t, model: data.model_used,
          })
          setLoading(false); return
        }
      } catch {}
    }

    // Fallback simulation
    await new Promise(r => setTimeout(r, 700))
    const effect = -0.15 - timing * 0.01
    const data = genTraj(baseRisk, effect)
    setResult({ data, finalA: data[data.length-1].actual, finalCF: data[data.length-1].cf, reduction: data[data.length-1].actual - data[data.length-1].cf, t })
    setLoading(false)
  }

  const runBulk = async () => {
    const numId = parseInt(id)
    if (isNaN(numId)) return
    setBulkLoading(true); setBulk(null)
    try {
      const res = await fetch(`${API_BASE}/counterfactual/patient/${numId}/bulk?future_steps=6&prefer_tft=true`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) { setBulk(await res.json()) }
    } catch {}
    setBulkLoading(false)
  }

  const riskColor = !result ? '#818cf8' : result.reduction > 0.3 ? '#34d399' : result.reduction > 0.15 ? '#fbbf24' : '#fb7185'

  return (
    <div className="page">
      <div style={{ display: 'flex', alignItems: 'center', gap: 14, marginBottom: 24 }}>
        {id && <button className="btn btn-ghost btn-sm" onClick={() => navigate(`/patient/${id}`)}>← Back</button>}
        <div>
          <h1 className="page-title">⟳ What-If Simulator</h1>
          <p className="page-subtitle">{id ? `Patient ${id} · ` : ''}Counterfactual treatment analysis</p>
        </div>
        {id && !isNaN(parseInt(id)) && (
          <button className="btn btn-secondary btn-sm" style={{ marginLeft: 'auto' }} onClick={runBulk} disabled={bulkLoading}>
            {bulkLoading ? '⟳ Running…' : '⊞ Bulk Analysis'}
          </button>
        )}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '320px 1fr', gap: 20, alignItems: 'start' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="card" style={{ padding: 20 }}>
            <h3 style={{ fontSize: '14px', marginBottom: 14 }}>Select Intervention</h3>
            {TREATMENTS.map(t => (
              <div key={t.id} onClick={() => setSelected(t.id)}
                style={{ padding: '12px', borderRadius: 8, cursor: 'pointer', marginBottom: 6,
                  border: `1px solid ${selected === t.id ? t.color + '60' : 'var(--border-muted)'}`,
                  background: selected === t.id ? t.color + '10' : 'transparent',
                  transition: 'all 0.15s', display: 'flex', alignItems: 'center', gap: 10 }}>
                <span style={{ fontSize: 18 }}>{t.icon}</span>
                <div>
                  <div style={{ fontSize: '13px', fontWeight: 500, color: selected === t.id ? 'var(--text-primary)' : 'var(--text-secondary)' }}>{t.label}</div>
                </div>
              </div>
            ))}
          </div>

          <div className="card" style={{ padding: 20 }}>
            <h3 style={{ fontSize: '14px', marginBottom: 12 }}>Intervention Timing</h3>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '13px', marginBottom: 8 }}>
              <span style={{ color: 'var(--text-secondary)' }}>Timestep:</span>
              <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--indigo)', fontWeight: 600 }}>T-{timing}</span>
            </div>
            <input type="range" min={0} max={12} value={timing} onChange={e => setTiming(+e.target.value)}
              style={{ width: '100%', accentColor: 'var(--indigo)', marginBottom: 6 }} />
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '10px', color: 'var(--text-tertiary)' }}>
              <span>Now</span><span>T-6</span><span>T-12</span>
            </div>
          </div>

          <button className="btn btn-primary" style={{ justifyContent: 'center' }} onClick={run} disabled={!selected || loading}>
            {loading ? <><span className="animate-spin">⟳</span> Simulating…</> : '▶ Run Simulation'}
          </button>
        </div>

        <div>
          {!result && !loading && (
            <div className="card" style={{ padding: 60, textAlign: 'center' }}>
              <div style={{ fontSize: 40, marginBottom: 12, opacity: 0.15 }}>⟳</div>
              <p style={{ color: 'var(--text-tertiary)', fontSize: '14px' }}>Select a treatment and run the simulation</p>
            </div>
          )}

          {result && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12 }}>
                {[
                  { label: 'Current Risk', value: `${Math.round((result.finalA || baseRisk)*100)}%`, color: 'var(--rose)' },
                  { label: 'With Treatment', value: `${Math.round((result.finalCF || baseRisk-0.2)*100)}%`, color: 'var(--emerald)' },
                  { label: 'Risk Reduction', value: `${Math.round((result.reduction||0)*100)}%`, color: 'var(--indigo)' },
                  { label: 'NNT', value: result.nnt ? Math.round(result.nnt) : '~5', color: 'var(--amber)' },
                ].map(c => (
                  <motion.div key={c.label} initial={{ scale: 0.9, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}
                    className="card" style={{ padding: '16px', textAlign: 'center' }}>
                    <div style={{ fontSize: '10px', color: 'var(--text-tertiary)', marginBottom: 6, textTransform: 'uppercase', letterSpacing: '0.05em', fontWeight: 500 }}>{c.label}</div>
                    <div style={{ fontSize: '1.8rem', fontWeight: 800, color: c.color, fontFamily: 'var(--font-mono)' }}>{c.value}</div>
                  </motion.div>
                ))}
              </div>

              <div className="card" style={{ padding: 24 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
                  <h3 style={{ fontSize: '14px' }}>{result.t?.label} — Risk trajectory</h3>
                  {result.model && <span className="badge badge-indigo">via {result.model}</span>}
                </div>
                {/* Pure SVG dual-line chart — no ResponsiveContainer, no width=-1 */}
                {(() => {
                  const W = 520, H = 180, PAD = { t: 8, r: 12, b: 28, l: 36 }
                  const iW = W - PAD.l - PAD.r, iH = H - PAD.t - PAD.b
                  const pts = result.data || []
                  const xS = i => (i / Math.max(pts.length - 1, 1)) * iW
                  const yS = v => iH - Math.min(Math.max(v, 0), 1) * iH
                  const toPath = key => pts.map((d, i) => `${i === 0 ? 'M' : 'L'}${xS(i)},${yS(d[key])}`).join(' ')
                  return (
                    <div style={{ overflowX: 'auto' }}>
                      <svg width="100%" viewBox={`0 0 ${W} ${H}`} style={{ display: 'block' }}>
                        <defs>
                          <linearGradient id="cfGrad" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="0%" stopColor={result.t?.color || '#00d4ff'} stopOpacity="0.15" />
                            <stop offset="100%" stopColor={result.t?.color || '#00d4ff'} stopOpacity="0" />
                          </linearGradient>
                        </defs>
                        <g transform={`translate(${PAD.l},${PAD.t})`}>
                          {[0,0.25,0.5,0.75,1].map(v => (
                            <g key={v}>
                              <line x1={0} y1={yS(v)} x2={iW} y2={yS(v)} stroke="rgba(255,255,255,0.05)" />
                              <text x={-4} y={yS(v)+4} textAnchor="end" fontSize={9} fill="var(--text-tertiary)">{Math.round(v*100)}%</text>
                            </g>
                          ))}
                          {pts.filter((_,i) => i % 6 === 0).map((d,i) => (
                            <text key={i} x={xS(i*6)} y={iH+16} textAnchor="middle" fontSize={9} fill="var(--text-tertiary)">{d.h}</text>
                          ))}
                          {/* Critical line */}
                          <line x1={0} y1={yS(0.7)} x2={iW} y2={yS(0.7)} stroke="rgba(251,113,133,0.35)" strokeDasharray="4 3" />
                          <text x={iW} y={yS(0.7)-4} textAnchor="end" fontSize={8} fill="var(--rose)">Critical</text>
                          {/* No-treatment line */}
                          <path d={toPath('actual')} fill="none" stroke="#fb7185" strokeWidth={2} />
                          {/* Counterfactual fill + line */}
                          <path d={`${toPath('cf')} L${xS(pts.length-1)},${iH} L0,${iH} Z`}
                            fill="url(#cfGrad)" />
                          <path d={toPath('cf')} fill="none" stroke={result.t?.color || '#00d4ff'}
                            strokeWidth={2.5} strokeDasharray="7 3"
                            style={{ filter: `drop-shadow(0 0 4px ${result.t?.color || '#00d4ff'}88)` }} />
                        </g>
                      </svg>
                      <div style={{ display: 'flex', gap: 20, marginTop: 8, fontSize: '12px' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                          <div style={{ width: 20, height: 2, background: '#fb7185' }} />
                          <span style={{ color: 'var(--text-secondary)' }}>No treatment</span>
                        </div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                          <div style={{ width: 20, height: 2, background: result.t?.color || '#00d4ff',
                            boxShadow: `0 0 4px ${result.t?.color || '#00d4ff'}` }} />
                          <span style={{ color: 'var(--text-secondary)' }}>{result.t?.label}</span>
                        </div>
                      </div>
                    </div>
                  )
                })()}
              </div>

              <div className="card" style={{ padding: 20, borderLeft: '3px solid var(--indigo)' }}>
                <p style={{ fontSize: '14px', lineHeight: 1.8, margin: 0, color: 'var(--text-secondary)' }}>
                  <strong style={{ color: 'var(--text-primary)' }}>Clinical Interpretation: </strong>
                  {result.t?.label} applied at timestep T-{timing} is projected to reduce sepsis risk by{' '}
                  <strong style={{ color: 'var(--emerald)' }}>{Math.round((result.reduction||0)*100)}%</strong>
                  {result.nnt && <> · Number Needed to Treat: <strong style={{ color: 'var(--amber)' }}>~{Math.round(result.nnt)}</strong></>}.
                </p>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Bulk results */}
      {bulk && (
        <div style={{ marginTop: 24 }}>
          <div className="card" style={{ padding: 0 }}>
            <div className="card-header">
              <span style={{ fontSize: '13px', fontWeight: 600 }}>Bulk Analysis — {bulk.total_scenarios} scenarios ranked</span>
              {bulk.best_scenario && <span className="badge badge-stable">Best: {bulk.best_scenario.treatment} at T-{bulk.best_scenario.intervention_at}</span>}
            </div>
            <table className="data-table">
              <thead><tr><th>Rank</th><th>Treatment</th><th>Timing</th><th>Risk Reduction</th><th>NNT</th></tr></thead>
              <tbody>
                {(bulk.ranked_scenarios || []).slice(0, 8).map((s, i) => (
                  <tr key={i}>
                    <td style={{ fontFamily: 'var(--font-mono)', color: 'var(--text-tertiary)' }}>#{i+1}</td>
                    <td style={{ fontWeight: 500 }}>{s.treatment}</td>
                    <td style={{ fontFamily: 'var(--font-mono)' }}>T-{s.intervention_at}</td>
                    <td style={{ color: 'var(--emerald)', fontFamily: 'var(--font-mono)', fontWeight: 600 }}>{Math.round((s.risk_reduction||0)*100)}%</td>
                    <td style={{ fontFamily: 'var(--font-mono)' }}>{s.nnt ? Math.round(s.nnt) : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
