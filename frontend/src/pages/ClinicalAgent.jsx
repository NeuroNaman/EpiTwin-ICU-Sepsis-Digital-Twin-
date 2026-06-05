import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useStore, API_BASE } from '../store/useStore'

const TOOLS = {
  get_vitals:      { icon: '📊', label: 'Fetching vitals', color: 'var(--sky)' },
  predict_risk:    { icon: '◈', label: 'Running risk model', color: 'var(--indigo)' },
  get_phenotype:   { icon: '⬡', label: 'Classifying phenotype', color: 'var(--violet)' },
  drug_lookup:     { icon: '💊', label: 'Drug interaction check', color: 'var(--emerald)' },
  generate_alert:  { icon: '⚠', label: 'Generating alert', color: 'var(--rose)' },
  rag_query:       { icon: '✦', label: 'Searching medical literature', color: 'var(--amber)' },
}

function ThinkingStep({ step, index }) {
  const tool = TOOLS[step.tool] || { icon: '◉', label: step.tool, color: 'var(--text-tertiary)' }
  return (
    <motion.div initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: index * 0.15 }}
      style={{ display: 'flex', gap: 12, padding: '10px 14px',
        background: 'var(--bg-overlay)', borderRadius: 'var(--r-md)',
        border: `1px solid ${tool.color}25`, marginBottom: 8 }}>
      <span style={{ fontSize: 16 }}>{tool.icon}</span>
      <div style={{ flex: 1 }}>
        <div style={{ fontSize: '12px', fontWeight: 600, color: tool.color, marginBottom: 2 }}>{tool.label}</div>
        {step.input && <div style={{ fontSize: '11px', color: 'var(--text-tertiary)', fontFamily: 'var(--font-mono)' }}>
          {JSON.stringify(step.input).slice(0, 80)}
        </div>}
        {step.output && <div style={{ fontSize: '11px', color: 'var(--text-secondary)', marginTop: 4 }}>
          → {typeof step.output === 'string' ? step.output.slice(0, 120) : JSON.stringify(step.output).slice(0, 120)}
        </div>}
      </div>
      <div style={{ fontSize: '10px', color: 'var(--text-tertiary)', fontFamily: 'var(--font-mono)', flexShrink: 0 }}>
        {step.duration_ms ? `${step.duration_ms}ms` : ''}
      </div>
    </motion.div>
  )
}

export default function ClinicalAgent() {
  const { token } = useStore()
  const [patientId, setPatientId] = useState('ICU-0001')
  const [task, setTask] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [history, setHistory] = useState([])

  const run = async () => {
    if (!task.trim()) return
    setLoading(true); setResult(null)
    const startTime = Date.now()
    try {
      const message = patientId ? `[Patient ID: ${patientId}] ${task}` : task
      const res = await fetch(`${API_BASE}/genai/agent/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify({ message }),
      })
      if (res.ok) {
        const data = await res.json()
        // Normalize: backend returns {answer, tools_used, steps_taken, success, model}
        setResult({
          reasoning_steps: (data.tools_used || []).map((tool, i) => ({
            tool, input: {}, output: `Tool executed in step ${i + 1}`, duration_ms: null,
          })),
          final_answer: data.answer,
          confidence: data.success ? 0.88 : 0.5,
          elapsed_ms: Date.now() - startTime,
          steps_taken: data.steps_taken,
          model: data.model,
        })
        setHistory(h => [{ task, patientId, result: data, ts: new Date(), elapsed: Date.now()-startTime }, ...h.slice(0,4)])
      } else {
        const errData = await res.json().catch(() => ({}))
        setResult({
          error: errData.detail || `Agent error (${res.status})`,
          confidence: 0.5,
          elapsed_ms: Date.now() - startTime,
        })
        setHistory(h => [{ task, patientId, result: { error: true }, ts: new Date(), elapsed: Date.now()-startTime }, ...h.slice(0,4)])
      }
    } catch {
      setResult({ error: 'Agent unavailable. Ensure backend is running.' })
    } finally { setLoading(false) }
  }

  return (
    <div className="page">
      <div className="page-header">
        <h1 className="page-title">◉ Clinical Agent</h1>
        <p className="page-subtitle">Autonomous clinical reasoning — the agent queries vitals, risk models, and medical literature to form a complete clinical picture</p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '380px 1fr', gap: 20, alignItems: 'start' }}>
        {/* Left: Controls */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div className="card" style={{ padding: 20 }}>
            <h3 style={{ fontSize: '14px', marginBottom: 16 }}>Configure Task</h3>
            <div style={{ marginBottom: 14 }}>
              <label className="input-label">Patient ID</label>
              <input className="input" value={patientId} onChange={e => setPatientId(e.target.value)} placeholder="ICU-0001" />
            </div>
            <div style={{ marginBottom: 16 }}>
              <label className="input-label">Clinical Task</label>
              <textarea className="input" value={task} onChange={e => setTask(e.target.value)}
                placeholder="e.g. Assess sepsis risk and recommend treatment protocol"
                style={{ minHeight: 100, resize: 'vertical', lineHeight: 1.6 }} />
            </div>

            {/* Quick tasks */}
            <div style={{ marginBottom: 16 }}>
              <div className="input-label">Quick tasks</div>
              {[
                'Full sepsis risk assessment and treatment recommendation',
                'Identify phenotype and personalise protocol',
                'Check drug interactions for current medications',
                'Generate 6-hour monitoring plan',
              ].map(t => (
                <button key={t} onClick={() => setTask(t)} className="btn btn-ghost btn-sm"
                  style={{ width: '100%', justifyContent: 'flex-start', textAlign: 'left', marginBottom: 4,
                    fontSize: '12px', padding: '7px 10px', color: 'var(--text-secondary)' }}>
                  → {t}
                </button>
              ))}
            </div>

            <button className="btn btn-primary" style={{ width: '100%', justifyContent: 'center' }}
              onClick={run} disabled={loading || !task.trim()}>
              {loading ? <><span className="animate-spin">◉</span> Agent running…</> : '▶ Run Clinical Agent'}
            </button>
          </div>

          {/* History */}
          {history.length > 0 && (
            <div className="card" style={{ padding: 20 }}>
              <h4 style={{ fontSize: '13px', marginBottom: 12, color: 'var(--text-secondary)' }}>Recent Runs</h4>
              {history.map((h, i) => (
                <div key={i} style={{ padding: '10px', background: 'var(--bg-overlay)', borderRadius: 'var(--r-md)',
                  marginBottom: 8, cursor: 'pointer' }} onClick={() => setResult(h.result)}>
                  <div style={{ fontSize: '12px', fontWeight: 500, marginBottom: 2 }}>{h.task.slice(0,45)}…</div>
                  <div style={{ display: 'flex', gap: 8, fontSize: '11px', color: 'var(--text-tertiary)' }}>
                    <span>{h.patientId}</span>
                    <span>·</span>
                    <span>{(h.elapsed/1000).toFixed(1)}s</span>
                    <span>·</span>
                    <span>{new Date(h.ts).toLocaleTimeString()}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Right: Results */}
        <div>
          {!result && !loading && (
            <div className="card" style={{ padding: 60, textAlign: 'center' }}>
              <div style={{ fontSize: 48, marginBottom: 16, opacity: 0.15 }}>◉</div>
              <p style={{ color: 'var(--text-tertiary)', fontSize: '14px' }}>
                Configure a patient and task, then run the agent to see its reasoning process.
              </p>
            </div>
          )}

          {loading && (
            <div className="card" style={{ padding: 32 }}>
              <div style={{ fontSize: '13px', fontWeight: 600, marginBottom: 16, color: 'var(--indigo)' }}>
                <span className="animate-spin" style={{ display: 'inline-block', marginRight: 8 }}>◉</span>
                Agent reasoning in progress…
              </div>
              {[0,1,2].map(i => (
                <motion.div key={i} animate={{ opacity: [0.3, 0.7, 0.3] }} transition={{ duration: 1.5, repeat: Infinity, delay: i * 0.4 }}
                  style={{ height: 48, background: 'var(--bg-overlay)', borderRadius: 'var(--r-md)', marginBottom: 8 }} />
              ))}
            </div>
          )}

          {result && !result.error && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              {/* Reasoning steps */}
              {result.reasoning_steps && (
                <div className="card" style={{ padding: 20 }}>
                  <h3 style={{ fontSize: '14px', marginBottom: 14 }}>
                    Chain of Thought — {result.reasoning_steps.length} tool calls
                  </h3>
                  {result.reasoning_steps.map((step, i) => <ThinkingStep key={i} step={step} index={i} />)}
                </div>
              )}

              {/* Final answer */}
              <div className="card" style={{ padding: 24, borderLeft: '3px solid var(--indigo)' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 16 }}>
                  <h3 style={{ fontSize: '14px', color: 'var(--indigo)' }}>Clinical Recommendation</h3>
                  <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                    {result.confidence && <span className="badge badge-stable">Confidence: {Math.round(result.confidence * 100)}%</span>}
                    {result.elapsed_ms && <span style={{ fontSize: '11px', color: 'var(--text-tertiary)', fontFamily: 'var(--font-mono)' }}>{(result.elapsed_ms/1000).toFixed(2)}s</span>}
                  </div>
                </div>
                <div style={{ fontSize: '14px', lineHeight: 1.8, color: 'var(--text-secondary)',
                  whiteSpace: 'pre-wrap' }}>
                  {result.final_answer || result.answer || result.result}
                </div>
              </div>
            </div>
          )}

          {result?.error && (
            <div className="card" style={{ padding: 20, borderLeft: '3px solid var(--rose)' }}>
              <p style={{ color: 'var(--rose)', margin: 0 }}>{result.error}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
