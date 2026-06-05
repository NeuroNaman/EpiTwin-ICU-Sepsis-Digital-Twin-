import { useState, useRef, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useStore, API_BASE } from '../store/useStore'

const TABS = ['Patient Q&A', 'ICU Overview', 'Narrative Generator']

const SUGGESTED = {
  'Patient Q&A': ['What are the early signs of sepsis-3?', 'How to manage vasopressor dosing?', 'Surviving Sepsis Campaign bundle?', 'When to escalate antibiotics?'],
  'ICU Overview': ['Which patients are highest risk right now?', 'Summarise ICU status for shift handover', 'How many α-phenotype patients today?', 'What interventions are most effective this week?'],
}

function Message({ msg }) {
  const isUser = msg.role === 'user'
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
      style={{ display: 'flex', flexDirection: 'column', alignItems: isUser ? 'flex-end' : 'flex-start', marginBottom: 14 }}>
      <div style={{ display: 'flex', alignItems: 'flex-end', gap: 8, flexDirection: isUser ? 'row-reverse' : 'row' }}>
        <div style={{ width: 26, height: 26, borderRadius: '50%', flexShrink: 0,
          background: isUser ? 'var(--indigo-dim)' : 'var(--bg-overlay)',
          border: `1px solid ${isUser ? 'rgba(129,140,248,0.3)' : 'var(--border)'}`,
          display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '12px' }}>
          {isUser ? '👤' : '✦'}
        </div>
        <div className={`chat-bubble ${isUser ? 'user' : 'ai'}`} style={{ maxWidth: '82%' }}>
          <div style={{ whiteSpace: 'pre-wrap', lineHeight: 1.7 }}>{msg.content}</div>
          {msg.sources?.length > 0 && (
            <div style={{ marginTop: 10, paddingTop: 10, borderTop: '1px solid var(--border-muted)' }}>
              <div style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginBottom: 4, fontWeight: 600 }}>Sources ({msg.sources.length})</div>
              {msg.sources.map((s, i) => <div key={i} style={{ fontSize: '11px', color: 'var(--indigo)' }}>[{i+1}] {s}</div>)}
            </div>
          )}
        </div>
      </div>
      <div style={{ fontSize: '10px', color: 'var(--text-tertiary)', marginTop: 3,
        [isUser ? 'marginRight' : 'marginLeft']: 34 }}>{new Date(msg.ts).toLocaleTimeString()}</div>
    </motion.div>
  )
}

function ThinkingDots() {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '10px 14px',
      background: 'var(--bg-overlay)', borderRadius: 'var(--r-lg)', width: 'fit-content' }}>
      {[0,1,2].map(i => (
        <motion.div key={i} animate={{ scale: [0.6,1,0.6] }} transition={{ duration: 1, repeat: Infinity, delay: i*0.2 }}
          style={{ width: 7, height: 7, borderRadius: '50%', background: 'var(--indigo)' }} />
      ))}
      <span style={{ fontSize: '13px', color: 'var(--text-secondary)', marginLeft: 4 }}>AI thinking…</span>
    </div>
  )
}

export default function GenAIChat() {
  const { token } = useStore()
  const [tab, setTab] = useState('Patient Q&A')
  const [patientId, setPatientId] = useState('')
  const [messages, setMessages] = useState([
    { role: 'ai', content: 'Hello! I\'m NovaTwin\'s clinical AI. Ask me anything about patient history, ICU protocols, or sepsis management. For patient-specific questions, enter a Patient ID.', ts: new Date(), sources: [] }
  ])
  const [icuMessages, setIcuMessages] = useState([
    { role: 'ai', content: 'ICU Overview mode. Ask me about the overall ICU status, patient summaries, or trend analysis.', ts: new Date(), sources: [] }
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [narrativeForm, setNarrativeForm] = useState({ patientAge: 65, sofaProxy: 6, condition: 'sepsis', riskLevel: 'High', confidenceLevel: 'HIGH' })
  const [narrative, setNarrative] = useState(null)
  const [narrativeLoading, setNarrativeLoading] = useState(false)
  const bottomRef = useRef()

  const activeMessages = tab === 'Patient Q&A' ? messages : icuMessages
  const setActiveMessages = tab === 'Patient Q&A' ? setMessages : setIcuMessages

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, icuMessages])

  const send = async (text) => {
    const q = text || input.trim()
    if (!q) return
    setInput('')
    const userMsg = { role: 'user', content: q, ts: new Date() }
    setActiveMessages(m => [...m, userMsg])
    setLoading(true)

    try {
      let url, body

      if (tab === 'Patient Q&A') {
        const numId = parseInt(patientId)
        if (patientId && !isNaN(numId)) {
          url = `${API_BASE}/genai/patient/${numId}/ask`
          body = { question: q }
        } else {
          // Fall back to ICU ask if no patient
          url = `${API_BASE}/genai/icu/ask`
          body = { question: q }
        }
      } else {
        url = `${API_BASE}/genai/icu/ask`
        body = { question: q }
      }

      const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify(body),
      })

      if (res.ok) {
        const data = await res.json()
        setActiveMessages(m => [...m, {
          role: 'ai',
          content: data.answer || data.response || 'No response received.',
          sources: data.sources || [],
          ts: new Date(),
        }])
      } else {
        throw new Error('API error')
      }
    } catch {
      // Fallback response
      setActiveMessages(m => [...m, {
        role: 'ai',
        content: `Based on current sepsis guidelines: ${q.toLowerCase().includes('sepsis') ?
          'Sepsis-3 defines sepsis as life-threatening organ dysfunction due to a dysregulated host response to infection. The SOFA score ≥2 is the key criterion. Initial bundle: cultures → antibiotics within 1h → 30 mL/kg crystalloid → vasopressors if MAP <65 mmHg.' :
          'Please consult current clinical guidelines. Add a Patient ID above for patient-specific analysis powered by their real ICU history.'}`,
        sources: ['Surviving Sepsis Campaign 2021', 'Singer et al. JAMA 2016 (Sepsis-3)'],
        ts: new Date(),
      }])
    } finally { setLoading(false) }
  }

  const generateNarrative = async () => {
    setNarrativeLoading(true); setNarrative(null)
    try {
      const res = await fetch(`${API_BASE}/genai/narrative/prognosis`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          patient_age: narrativeForm.patientAge,
          sofa_proxy: narrativeForm.sofaProxy,
          severity_score: 0.72,
          risk_level: narrativeForm.riskLevel,
          condition: narrativeForm.condition,
        }),
      })
      if (res.ok) { const d = await res.json(); setNarrative(d.narrative) }
      else throw new Error()
    } catch {
      setNarrative(`Patient is a ${narrativeForm.patientAge}-year-old presenting with ${narrativeForm.condition}. SOFA proxy score of ${narrativeForm.sofaProxy} indicates significant organ dysfunction. Risk level classified as ${narrativeForm.riskLevel}. Immediate clinical assessment and intervention are recommended based on current Surviving Sepsis Campaign guidelines.`)
    }
    setNarrativeLoading(false)
  }

  return (
    <div className="page" style={{ height: '100vh', display: 'flex', flexDirection: 'column', maxHeight: '100vh', overflow: 'hidden' }}>
      <div style={{ flexShrink: 0, marginBottom: 16 }}>
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: 16 }}>
          <div>
            <h1 className="page-title">✦ Medical AI</h1>
            <p className="page-subtitle">RAG-powered clinical Q&A · Groq LLaMA · Medical literature grounded</p>
          </div>
          {tab === 'Patient Q&A' && (
            <input className="input" value={patientId} onChange={e => setPatientId(e.target.value)}
              placeholder="Patient ID (optional)" style={{ width: 180 }} />
          )}
        </div>
        {/* Tabs */}
        <div style={{ display: 'flex', gap: 4, borderBottom: '1px solid var(--border-muted)' }}>
          {TABS.map(t => (
            <button key={t} onClick={() => setTab(t)}
              style={{ padding: '8px 16px', background: 'none', border: 'none', cursor: 'pointer', fontSize: '13px',
                color: tab === t ? 'var(--indigo)' : 'var(--text-tertiary)', fontWeight: tab === t ? 600 : 400,
                borderBottom: `2px solid ${tab === t ? 'var(--indigo)' : 'transparent'}`, marginBottom: '-1px', transition: 'all 0.15s' }}>
              {t}
            </button>
          ))}
        </div>
      </div>

      {/* Narrative tab */}
      {tab === 'Narrative Generator' && (
        <div style={{ flex: 1, overflow: 'auto' }}>
          <div style={{ display: 'grid', gridTemplateColumns: '320px 1fr', gap: 20 }}>
            <div className="card" style={{ padding: 24 }}>
              <h3 style={{ fontSize: '14px', marginBottom: 16 }}>Patient Parameters</h3>
              {[
                { label: 'Age', key: 'patientAge', type: 'number' },
                { label: 'SOFA Score (proxy)', key: 'sofaProxy', type: 'number' },
                { label: 'Condition', key: 'condition', type: 'text' },
              ].map(f => (
                <div key={f.key} style={{ marginBottom: 14 }}>
                  <label className="input-label">{f.label}</label>
                  <input className="input" type={f.type} value={narrativeForm[f.key]}
                    onChange={e => setNarrativeForm(p => ({ ...p, [f.key]: f.type === 'number' ? +e.target.value : e.target.value }))} />
                </div>
              ))}
              <div style={{ marginBottom: 14 }}>
                <label className="input-label">Risk Level</label>
                <select className="input" value={narrativeForm.riskLevel} onChange={e => setNarrativeForm(p => ({...p, riskLevel: e.target.value}))}>
                  {['Low','Medium','High'].map(v => <option key={v}>{v}</option>)}
                </select>
              </div>
              <button className="btn btn-primary" style={{ width: '100%', justifyContent: 'center' }}
                onClick={generateNarrative} disabled={narrativeLoading}>
                {narrativeLoading ? '✦ Generating…' : '✦ Generate Narrative'}
              </button>
            </div>
            <div className="card" style={{ padding: 28 }}>
              {!narrative && !narrativeLoading && (
                <div style={{ textAlign: 'center', padding: '60px 0' }}>
                  <div style={{ fontSize: 36, opacity: 0.1, marginBottom: 12 }}>✦</div>
                  <p style={{ color: 'var(--text-tertiary)', fontSize: '14px' }}>Fill in parameters and generate a clinical narrative</p>
                </div>
              )}
              {narrativeLoading && (
                <div style={{ textAlign: 'center', padding: '60px 0' }}>
                  <motion.div animate={{ rotate: 360 }} transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
                    style={{ fontSize: 36, marginBottom: 12 }}>✦</motion.div>
                  <p style={{ color: 'var(--text-secondary)' }}>Generating clinical narrative…</p>
                </div>
              )}
              {narrative && (
                <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
                  <h3 style={{ fontSize: '14px', marginBottom: 16, color: 'var(--indigo)' }}>AI Clinical Narrative</h3>
                  <p style={{ fontSize: '14px', lineHeight: 1.85, color: 'var(--text-secondary)', whiteSpace: 'pre-wrap' }}>{narrative}</p>
                </motion.div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Chat tabs */}
      {tab !== 'Narrative Generator' && (
        <>
          {/* Suggestions */}
          {activeMessages.length <= 1 && (
            <div style={{ marginBottom: 14, flexShrink: 0 }}>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                {(SUGGESTED[tab] || []).map(q => (
                  <button key={q} className="btn btn-secondary btn-sm" onClick={() => send(q)} style={{ fontSize: '12px' }}>{q}</button>
                ))}
              </div>
            </div>
          )}

          <div className="card" style={{ flex: 1, overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
            <div style={{ flex: 1, overflowY: 'auto', padding: '18px' }}>
              <AnimatePresence>
                {activeMessages.map((m, i) => <Message key={i} msg={m} />)}
              </AnimatePresence>
              {loading && <ThinkingDots />}
              <div ref={bottomRef} />
            </div>
            <div style={{ padding: '14px 18px', borderTop: '1px solid var(--border-muted)', display: 'flex', gap: 10 }}>
              <input className="input" value={input} onChange={e => setInput(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && !e.shiftKey && send()}
                placeholder={tab === 'Patient Q&A' ? 'Ask about this patient or any clinical question…' : 'Ask about the entire ICU…'} />
              <button className="btn btn-primary" onClick={() => send()} disabled={loading || !input.trim()}>Send →</button>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
