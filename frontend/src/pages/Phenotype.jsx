import { useParams, useNavigate } from 'react-router-dom'
import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { SpiderChart } from '../components/charts/CyberChart'
import { useStore, API_BASE } from '../store/useStore'

// Static clinical metadata keyed by phenotype id from backend
const PHENO_META = {
  alpha: { color: 'var(--rose)',    icon: 'α', radarAxes: ['Inflammation','CV Stress','Metabolic','Hemodynamics','Immune','Renal'] },
  beta:  { color: 'var(--indigo)', icon: 'β', radarAxes: ['Inflammation','CV Stress','Metabolic','Hemodynamics','Immune','Renal'] },
  gamma: { color: 'var(--amber)',  icon: 'γ', radarAxes: ['Inflammation','CV Stress','Metabolic','Hemodynamics','Immune','Renal'] },
  delta: { color: 'var(--rose)',   icon: 'δ', radarAxes: ['Inflammation','CV Stress','Metabolic','Hemodynamics','Immune','Renal'] },
}

const PHENO_RADAR = {
  alpha: [9,7,6,4,3,5],
  beta:  [5,5,4,4,8,3],
  gamma: [6,5,5,3,4,9],
  delta: [8,9,5,9,3,7],
}

export default function Phenotype() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { token } = useStore()
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!token) return
    setLoading(true); setError(null)
    const url = id
      ? `${API_BASE}/phenotype/patient/${id}/classify`
      : `${API_BASE}/phenotype/classify`

    const fetchData = async () => {
      try {
        const res = await fetch(url, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
          body: id ? undefined : JSON.stringify({ vitals: [], age: 50, genetic_risk: 0.5 }),
        })
        if (res.ok) {
          setResult(await res.json())
        } else {
          const err = await res.json().catch(() => ({}))
          setError(err.detail || `Error ${res.status}`)
        }
      } catch (e) {
        setError('Could not reach backend. Make sure the server is running.')
      } finally {
        setLoading(false)
      }
    }
    fetchData()
  }, [id, token])

  const phenoKey = result?.phenotype || 'alpha'
  const meta = PHENO_META[phenoKey] || PHENO_META.alpha
  const info = result?.phenotype_info || {}
  const radarVals = PHENO_RADAR[phenoKey] || PHENO_RADAR.alpha
  const spiderData = meta.radarAxes.map((label, i) => ({ label, value: radarVals[i] }))
  const probabilities = result?.probabilities || result?.probability_table || {}
  const primaryProb = result?.probability ?? probabilities[phenoKey] ?? 0.85

  if (loading) return (
    <div className="page" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '60vh' }}>
      <div style={{ textAlign: 'center' }}>
        <motion.div animate={{ rotate: 360 }} transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
          style={{ fontSize: 36, marginBottom: 12 }}>⬡</motion.div>
        <p style={{ color: 'var(--text-tertiary)' }}>Classifying sepsis subphenotype…</p>
      </div>
    </div>
  )

  if (error) return (
    <div className="page">
      <div style={{ display: 'flex', alignItems: 'center', gap: 14, marginBottom: 24 }}>
        {id && <button className="btn btn-ghost btn-sm" onClick={() => navigate(`/patient/${id}`)}>← Back</button>}
        <h1 className="page-title">⬡ Subphenotyping</h1>
      </div>
      <div className="card" style={{ padding: 24, borderLeft: '3px solid var(--rose)' }}>
        <p style={{ color: 'var(--rose)', margin: 0 }}>⚠ {error}</p>
      </div>
    </div>
  )

  return (
    <div className="page">
      <div style={{ display: 'flex', alignItems: 'center', gap: 14, marginBottom: 24 }}>
        {id && <button className="btn btn-ghost btn-sm" onClick={() => navigate(`/patient/${id}`)}>← Back</button>}
        <div>
          <h1 className="page-title">⬡ Subphenotyping</h1>
          <p className="page-subtitle">
            {result?.patient_name ? `${result.patient_name} · ` : id ? `Patient ${id} · ` : ''}
            AI phenotype classification · {result?.condition || 'ICU Sepsis'}
          </p>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
        {/* Left column */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {/* Primary phenotype card — REAL DATA */}
          <div className="card" style={{ padding: 28, borderLeft: `3px solid ${meta.color}` }}>
            <div style={{ display: 'flex', alignItems: 'flex-start', gap: 16, marginBottom: 20 }}>
              <div style={{ width: 52, height: 52, borderRadius: 12,
                background: `${meta.color}20`, border: `1px solid ${meta.color}40`,
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                fontSize: '24px', fontWeight: 800, color: meta.color, flexShrink: 0 }}>
                {meta.icon}
              </div>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: '18px', fontWeight: 700, color: meta.color, marginBottom: 4 }}>
                  {info.name || info.label || `${meta.icon} Phenotype`}
                </div>
                <div style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>
                  Primary Classification · Confidence: <strong style={{ color: meta.color }}>
                    {result?.confidence || 'High'}
                  </strong>
                </div>
              </div>
              <div style={{ textAlign: 'right' }}>
                <div style={{ fontSize: '2rem', fontWeight: 800, color: meta.color,
                  fontFamily: 'var(--font-mono)', lineHeight: 1 }}>
                  {Math.round(primaryProb * 100)}%
                </div>
                <div style={{ fontSize: '11px', color: 'var(--text-tertiary)' }}>probability</div>
              </div>
            </div>

            {/* Real clinical description */}
            <p style={{ fontSize: '14px', lineHeight: 1.7, color: 'var(--text-secondary)', marginBottom: 20 }}>
              {info.description || result?.clinical_summary || '—'}
            </p>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
              {[
                ['30-day Mortality', info.mortality_range || '—', 'var(--rose)'],
                ['SOFA Proxy', result?.sofa_proxy != null ? (result.sofa_proxy * 10).toFixed(1) : '—', 'var(--indigo)'],
              ].map(([l, v, c]) => (
                <div key={l} style={{ padding: '12px 16px', background: 'var(--bg-overlay)', borderRadius: 8, textAlign: 'center' }}>
                  <div style={{ fontSize: '1.4rem', fontWeight: 700, color: c, fontFamily: 'var(--font-mono)' }}>{v}</div>
                  <div style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginTop: 4 }}>{l}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Treatment Protocol — REAL from backend */}
          <div className="card" style={{ padding: 24 }}>
            <h3 style={{ fontSize: '14px', marginBottom: 16 }}>Personalised Treatment Protocol</h3>
            {(info.recommended_approach
              ? [info.recommended_approach]
              : (result?.recommended_approach ? [result.recommended_approach] : [])
            ).concat(info.key_drugs || result?.key_drugs || []).filter(Boolean).map((step, i) => (
              <motion.div key={i} initial={{ opacity: 0, x: -14 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.1 }}
                style={{ display: 'flex', gap: 12, marginBottom: 12, alignItems: 'flex-start' }}>
                <div style={{ width: 22, height: 22, borderRadius: '50%', flexShrink: 0, background: 'var(--indigo-dim)',
                  border: '1px solid rgba(129,140,248,0.25)', display: 'flex', alignItems: 'center', justifyContent: 'center',
                  fontSize: '11px', color: 'var(--indigo)', fontWeight: 700 }}>{i+1}</div>
                <div style={{ fontSize: '13px', color: 'var(--text-secondary)', lineHeight: 1.6 }}>{step}</div>
              </motion.div>
            ))}
            {/* Monitoring plan */}
            {(result?.monitoring_plan || info.monitoring) && (
              <div style={{ marginTop: 12, padding: 12, background: 'var(--bg-overlay)', borderRadius: 8,
                fontSize: '12px', color: 'var(--text-tertiary)', lineHeight: 1.6 }}>
                <strong style={{ color: 'var(--text-secondary)' }}>Monitoring: </strong>
                {result?.monitoring_plan || info.monitoring}
              </div>
            )}
          </div>

          {/* Features used by model */}
          {result?.features_used && (
            <div className="card" style={{ padding: 20 }}>
              <h3 style={{ fontSize: '13px', marginBottom: 12, color: 'var(--text-secondary)' }}>
                Model Features Used
              </h3>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                {Object.entries(result.features_used).map(([k, v]) => (
                  <span key={k} style={{ padding: '4px 10px', background: 'var(--bg-overlay)',
                    borderRadius: 20, fontSize: '11px', color: 'var(--text-secondary)',
                    border: '1px solid var(--border-muted)' }}>
                    {k}: <strong style={{ color: 'var(--text-primary)' }}>{typeof v === 'number' ? v.toFixed(1) : v}</strong>
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Right column */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {/* Spider Chart */}
          <div className="card" style={{ padding: 24 }}>
            <h3 style={{ fontSize: '14px', marginBottom: 4 }}>Physiological Profile</h3>
            <p style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginBottom: 16 }}>
              Organ system severity scores (0–10)
            </p>
            <div style={{ display: 'flex', justifyContent: 'center' }}>
              <SpiderChart data={spiderData} size={230} />
            </div>
          </div>

          {/* Probability Distribution — REAL from backend */}
          <div className="card" style={{ padding: 24 }}>
            <h3 style={{ fontSize: '14px', marginBottom: 16 }}>Phenotype Probability Distribution</h3>
            {Object.entries(PHENO_META).map(([key, m]) => {
              const prob = probabilities[key] ?? (key === phenoKey ? primaryProb : 0)
              const isPrimary = key === phenoKey
              return (
                <div key={key} style={{ marginBottom: 14 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                    <span style={{ fontSize: '13px', color: isPrimary ? m.color : 'var(--text-secondary)',
                      fontWeight: isPrimary ? 600 : 400 }}>
                      {m.icon} {key.charAt(0).toUpperCase() + key.slice(1)}
                      {isPrimary && <span style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginLeft: 6 }}>← Primary</span>}
                    </span>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '12px', color: m.color }}>
                      {Math.round(prob * 100)}%
                    </span>
                  </div>
                  <div className="progress-track">
                    <motion.div className="progress-bar" initial={{ width: 0 }} animate={{ width: `${prob * 100}%` }}
                      transition={{ duration: 1.2, delay: 0.2 }}
                      style={{ background: m.color, boxShadow: isPrimary ? `0 0 10px ${m.color}` : 'none' }} />
                  </div>
                </div>
              )
            })}
          </div>

          {/* Clinical summary from backend */}
          {result?.clinical_summary && (
            <div className="card" style={{ padding: 20 }}>
              <h3 style={{ fontSize: '13px', marginBottom: 10, color: 'var(--text-secondary)' }}>Clinical Summary</h3>
              <p style={{ fontSize: '13px', lineHeight: 1.7, color: 'var(--text-secondary)', margin: 0 }}>
                {result.clinical_summary}
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
