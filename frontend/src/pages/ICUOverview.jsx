import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { useStore, API_BASE } from '../store/useStore'

const PHENO_COLORS = {
  alpha: '#38bdf8', beta: '#34d399', gamma: '#fbbf24', delta: '#fb7185'
}
const PHENO_ICONS = { alpha: 'α', beta: 'β', gamma: 'γ', delta: 'δ' }

export default function ICUOverview() {
  const { token } = useStore()
  const [overview, setOverview] = useState(null)
  const [catalogue, setCatalogue] = useState(null)
  const [tab, setTab] = useState('overview')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!token) return
    setLoading(true)
    const hdrs = { Authorization: `Bearer ${token}` }

    Promise.all([
      fetch(`${API_BASE}/phenotype/icu-overview`, { headers: hdrs }).then(r => r.json()).catch(() => null),
      fetch(`${API_BASE}/phenotype/catalogue`, { headers: hdrs }).then(r => r.json()).catch(() => null),
    ]).then(([ov, cat]) => {
      setOverview(ov)
      setCatalogue(cat)
      setLoading(false)
    })
  }, [token])

  const riskColor = (r) =>
    r?.includes('CRITICAL') ? 'var(--rose)' :
    r?.includes('HIGH') ? 'var(--amber)' :
    r?.includes('MODERATE') ? 'var(--indigo)' : 'var(--emerald)'

  return (
    <div className="page">
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: 24 }}>
        <div>
          <h1 className="page-title">⬡ ICU Phenotype Overview</h1>
          <p className="page-subtitle">Sepsis subphenotype distribution across all ICU patients</p>
        </div>
        {overview && (
          <div style={{
            padding: '10px 18px', borderRadius: 'var(--r-md)', fontSize: '13px', fontWeight: 600,
            background: `${riskColor(overview.icu_risk_summary)}18`,
            border: `1px solid ${riskColor(overview.icu_risk_summary)}40`,
            color: riskColor(overview.icu_risk_summary),
          }}>
            {overview.icu_risk_summary}
          </div>
        )}
      </div>

      {/* Tabs */}
      <div style={{ display: 'flex', gap: 4, marginBottom: 24, borderBottom: '1px solid var(--border-muted)' }}>
        {[{ id: 'overview', label: 'ICU Distribution' }, { id: 'patients', label: 'Patient List' }, { id: 'catalogue', label: 'Phenotype Guide' }].map(t => (
          <button key={t.id} onClick={() => setTab(t.id)} style={{
            padding: '10px 18px', background: 'none', border: 'none', cursor: 'pointer', fontSize: '14px',
            color: tab === t.id ? 'var(--indigo)' : 'var(--text-tertiary)',
            fontWeight: tab === t.id ? 600 : 400,
            borderBottom: `2px solid ${tab === t.id ? 'var(--indigo)' : 'transparent'}`,
            marginBottom: '-1px', transition: 'all 0.15s',
          }}>{t.label}</button>
        ))}
      </div>

      {loading && (
        <div style={{ textAlign: 'center', padding: '60px 0', color: 'var(--text-tertiary)' }}>
          <div className="animate-spin" style={{ fontSize: 24, marginBottom: 12 }}>◌</div>
          Loading ICU data…
        </div>
      )}

      {/* OVERVIEW TAB */}
      {!loading && tab === 'overview' && overview && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
          {/* Summary stats */}
          <div className="grid-4" style={{ marginBottom: 24 }}>
            {['alpha', 'beta', 'gamma', 'delta'].map(ph => {
              const d = overview.phenotype_distribution?.[ph] || {}
              return (
                <motion.div key={ph} initial={{ y: 12, opacity: 0 }} animate={{ y: 0, opacity: 1 }}
                  transition={{ delay: ['alpha','beta','gamma','delta'].indexOf(ph) * 0.08 }}
                  className="card" style={{ padding: 20, borderTop: `3px solid ${PHENO_COLORS[ph]}` }}>
                  <div style={{ fontSize: '2.2rem', fontWeight: 800, color: PHENO_COLORS[ph], fontFamily: 'var(--font-mono)', lineHeight: 1 }}>
                    {PHENO_ICONS[ph]}
                  </div>
                  <div style={{ fontSize: '12px', color: 'var(--text-tertiary)', marginTop: 8, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                    {ph} phenotype
                  </div>
                  <div style={{ fontSize: '2rem', fontWeight: 700, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', marginTop: 4 }}>
                    {d.count ?? 0}
                  </div>
                  <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: 2 }}>{d.percent ?? 0}% of ICU</div>
                  {/* bar */}
                  <div className="progress-track" style={{ marginTop: 12 }}>
                    <motion.div className="progress-bar" initial={{ width: 0 }} animate={{ width: `${d.percent ?? 0}%` }}
                      transition={{ duration: 1 }} style={{ background: PHENO_COLORS[ph] }} />
                  </div>
                </motion.div>
              )
            })}
          </div>

          {/* Critical patients alert */}
          {overview.critical_patients?.length > 0 && (
            <div className="card" style={{ padding: 20, borderLeft: '3px solid var(--rose)', marginBottom: 20 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
                <div className="status-dot critical" />
                <span style={{ fontSize: '13px', fontWeight: 600, color: 'var(--rose)' }}>
                  Delta (δ) Phenotype — Critical Patients
                </span>
              </div>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                {overview.critical_patients.map(name => (
                  <span key={name} className="badge badge-critical">{name}</span>
                ))}
              </div>
              <p style={{ fontSize: '12px', margin: '8px 0 0', color: 'var(--text-secondary)' }}>
                Delta phenotype associated with coagulopathy + highest mortality risk. Immediate escalation protocols recommended.
              </p>
            </div>
          )}

          {/* Note */}
          {overview.note && (
            <div style={{ padding: '10px 16px', background: 'var(--bg-elevated)', borderRadius: 'var(--r-md)',
              fontSize: '12px', color: 'var(--text-tertiary)', border: '1px solid var(--border-muted)' }}>
              ⚠ {overview.note}
            </div>
          )}
        </motion.div>
      )}

      {/* PATIENTS TAB */}
      {!loading && tab === 'patients' && overview && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
          <div className="card" style={{ padding: 0 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Patient</th><th>Age</th><th>Condition</th>
                  <th>Phenotype</th><th>Probability</th><th>Confidence</th><th>Mortality Est.</th>
                </tr>
              </thead>
              <tbody>
                {(overview.patients || []).map((p, i) => (
                  <motion.tr key={p.patient_id} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: i * 0.04 }}>
                    <td>
                      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '11px', color: 'var(--text-tertiary)' }}>#{p.patient_id}</div>
                      <div style={{ fontWeight: 500 }}>{p.name}</div>
                    </td>
                    <td style={{ fontFamily: 'var(--font-mono)' }}>{p.age}</td>
                    <td style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>{p.condition}</td>
                    <td>
                      <span style={{
                        padding: '3px 10px', borderRadius: 20, fontSize: '12px', fontWeight: 700,
                        background: `${PHENO_COLORS[p.phenotype]}18`,
                        color: PHENO_COLORS[p.phenotype],
                        border: `1px solid ${PHENO_COLORS[p.phenotype]}40`,
                      }}>
                        {PHENO_ICONS[p.phenotype]} {p.label || p.phenotype}
                      </span>
                    </td>
                    <td style={{ fontFamily: 'var(--font-mono)', color: 'var(--indigo)' }}>
                      {p.probability != null ? `${Math.round(p.probability * 100)}%` : '—'}
                    </td>
                    <td>
                      <span className={`badge badge-${p.confidence === 'HIGH' ? 'stable' : p.confidence === 'MEDIUM' ? 'warning' : 'critical'}`}>
                        {p.confidence}
                      </span>
                    </td>
                    <td style={{ fontFamily: 'var(--font-mono)', fontSize: '12px', color: 'var(--text-secondary)' }}>
                      {p.mortality_range || '—'}
                    </td>
                  </motion.tr>
                ))}
              </tbody>
            </table>
          </div>
        </motion.div>
      )}

      {/* CATALOGUE TAB */}
      {!loading && tab === 'catalogue' && catalogue && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
            {Object.entries(catalogue?.phenotypes || catalogue || {}).map(([key, ph], i) => (
              <motion.div key={key} initial={{ y: 12, opacity: 0 }} animate={{ y: 0, opacity: 1 }}
                transition={{ delay: i * 0.1 }} className="card"
                style={{ padding: 24, borderTop: `3px solid ${PHENO_COLORS[key] || 'var(--indigo)'}` }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
                  <div style={{ width: 40, height: 40, borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center',
                    background: `${PHENO_COLORS[key]}20`, fontSize: '1.4rem', fontWeight: 800, color: PHENO_COLORS[key] }}>
                    {PHENO_ICONS[key]}
                  </div>
                  <div>
                    <h3 style={{ fontSize: '15px', color: PHENO_COLORS[key], marginBottom: 2 }}>
                      {ph.label || ph.name || key}
                    </h3>
                    <div style={{ fontSize: '11px', color: 'var(--text-tertiary)' }}>
                      Mortality: {ph.mortality_range || ph.mortality || '—'}
                    </div>
                  </div>
                </div>
                {ph.characteristics && (
                  <div style={{ marginBottom: 12 }}>
                    <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-tertiary)', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 6 }}>Characteristics</div>
                    <ul style={{ paddingLeft: 16, fontSize: '12px', color: 'var(--text-secondary)', lineHeight: 1.8 }}>
                      {(Array.isArray(ph.characteristics) ? ph.characteristics : [ph.characteristics]).map((c, j) => (
                        <li key={j}>{c}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {ph.treatment_approach && (
                  <div style={{ padding: '10px 14px', background: `${PHENO_COLORS[key]}0d`, borderRadius: 8, borderLeft: `3px solid ${PHENO_COLORS[key]}` }}>
                    <div style={{ fontSize: '11px', fontWeight: 600, color: PHENO_COLORS[key], marginBottom: 4 }}>TREATMENT APPROACH</div>
                    <div style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>{ph.treatment_approach}</div>
                  </div>
                )}
              </motion.div>
            ))}
          </div>
        </motion.div>
      )}

      {!loading && !overview && (
        <div style={{ textAlign: 'center', padding: '60px 0', color: 'var(--text-tertiary)' }}>
          <div style={{ fontSize: 36, marginBottom: 12, opacity: 0.2 }}>⬡</div>
          <p>Could not load ICU overview. Ensure the backend is running.</p>
        </div>
      )}
    </div>
  )
}
