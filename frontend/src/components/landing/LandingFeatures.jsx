import { motion, useInView } from 'framer-motion'
import { useRef } from 'react'
import { useNavigate } from 'react-router-dom'

const BENTO = [
  {
    size: 'large', icon: '◈', title: 'TFT Interpretable AI',
    desc: 'Temporal Fusion Transformer with variable selection networks. See exactly which vitals triggered the alert — attention weights visualised per timestep.',
    tag: 'AUC 0.9199', color: '#00d4ff',
  },
  {
    size: 'small', icon: '⬡', title: '3D Digital Twin',
    desc: 'Live anatomical model — heart, lungs, brain, kidneys pulsing in real-time from ICU streams.',
    tag: 'Real-time', color: '#a78bfa',
  },
  {
    size: 'small', icon: '⟳', title: 'What-If Simulator',
    desc: '"What if antibiotics started 4h earlier?" — quantified risk reduction with NNT.',
    tag: 'Counterfactual', color: '#34d399',
  },
  {
    size: 'small', icon: '✦', title: 'Medical AI Chat',
    desc: 'RAG-powered Q&A grounded in peer-reviewed literature and live patient history.',
    tag: 'Groq + LLaMA', color: '#fbbf24',
  },
  {
    size: 'small', icon: '◉', title: 'Clinical Agent',
    desc: 'Autonomous ReAct agent — queries vitals, runs simulations, searches literature in one step.',
    tag: 'Chain-of-Thought', color: '#fb7185',
  },
  {
    size: 'medium', icon: '⬡', title: 'Subphenotyping',
    desc: 'Classify every patient into α/β/γ/δ phenotype with personalised treatment protocol. α = Hyperinflammatory, δ = Coagulopathic.',
    tag: 'α β γ δ', color: '#818cf8',
  },
  {
    size: 'medium', icon: '⊞', title: 'Multi-Patient Compare',
    desc: 'Side-by-side differential analysis of up to 4 patients — risk trajectories overlaid on the same chart.',
    tag: 'Risk overlay', color: '#00d4ff',
  },
]

function BentoCard({ item, index }) {
  const ref = useRef()
  const inView = useInView(ref, { once: true, margin: '-60px' })
  const isLarge  = item.size === 'large'
  const isMedium = item.size === 'medium'

  return (
    <motion.div ref={ref}
      initial={{ opacity: 0, y: 32 }} animate={inView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.55, delay: index * 0.07 }}
      whileHover={{ y: -4, borderColor: `${item.color}50` }}
      style={{
        gridColumn: isLarge ? 'span 2' : isMedium ? 'span 2' : 'span 1',
        padding: isLarge ? '32px 36px' : '24px 24px',
        background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.07)',
        borderRadius: 16, position: 'relative', overflow: 'hidden',
        transition: 'all 0.25s', cursor: 'default',
      }}>
      {/* Glow */}
      <div style={{
        position: 'absolute', top: -40, right: -40, width: 150, height: 150,
        borderRadius: '50%', background: `radial-gradient(circle, ${item.color}12, transparent 70%)`,
        pointerEvents: 'none',
      }} />
      {/* Tag */}
      <div style={{
        display: 'inline-flex', alignItems: 'center', gap: 6, padding: '3px 10px',
        background: `${item.color}15`, border: `1px solid ${item.color}30`,
        borderRadius: 20, fontSize: 10, fontWeight: 700, color: item.color,
        fontFamily: 'monospace', letterSpacing: '0.06em', marginBottom: 16, textTransform: 'uppercase',
      }}>{item.tag}</div>

      <div style={{ fontSize: isLarge ? 28 : 20, marginBottom: 10, color: item.color }}>{item.icon}</div>
      <h3 style={{ fontSize: isLarge ? 20 : 15, fontWeight: 700, color: '#fff', marginBottom: 8, lineHeight: 1.2 }}>{item.title}</h3>
      <p style={{ fontSize: 13, color: 'rgba(255,255,255,0.45)', lineHeight: 1.7, margin: 0 }}>{item.desc}</p>
    </motion.div>
  )
}

function StepItem({ num, title, desc, color, delay }) {
  const ref = useRef()
  const inView = useInView(ref, { once: true })
  return (
    <motion.div ref={ref} initial={{ opacity: 0, x: -24 }} animate={inView ? { opacity: 1, x: 0 } : {}}
      transition={{ delay, duration: 0.5 }}
      style={{ display: 'flex', gap: 24, padding: '28px 0', borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
      <div style={{ width: 48, height: 48, borderRadius: 12, flexShrink: 0,
        background: `${color}15`, border: `1px solid ${color}30`,
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        fontSize: 18, fontWeight: 900, color, fontFamily: 'monospace' }}>{num}</div>
      <div>
        <h4 style={{ fontSize: 16, fontWeight: 700, color: '#fff', marginBottom: 6 }}>{title}</h4>
        <p style={{ fontSize: 13, color: 'rgba(255,255,255,0.45)', lineHeight: 1.7, margin: 0 }}>{desc}</p>
      </div>
    </motion.div>
  )
}

export default function LandingFeatures() {
  const navigate = useNavigate()
  const tickerRef = useRef()

  const MARQUEE_ITEMS = [
    '🔴 ICU-0023 · Sepsis Risk: 91%', '🟡 ICU-0107 · Alert: Glucose spike', '🟢 ICU-0044 · Stable · AUC nominal',
    '🔴 ICU-0218 · Phenotype δ · URGENT', '🟡 ICU-0055 · Inflammation rising', '🟢 ICU-0301 · TFT: Low risk',
  ]

  return (
    <div style={{ background: '#00010a' }}>

      {/* Live Ticker */}
      <div style={{ background: 'rgba(0,212,255,0.06)', borderTop: '1px solid rgba(0,212,255,0.15)', borderBottom: '1px solid rgba(0,212,255,0.15)', padding: '10px 0', overflow: 'hidden' }}>
        <motion.div animate={{ x: ['0%', '-50%'] }} transition={{ duration: 22, repeat: Infinity, ease: 'linear' }}
          style={{ display: 'flex', gap: 60, whiteSpace: 'nowrap', width: 'max-content' }}>
          {[...MARQUEE_ITEMS, ...MARQUEE_ITEMS].map((item, i) => (
            <span key={i} style={{ fontSize: 12, color: 'rgba(0,212,255,0.7)', fontFamily: 'monospace', letterSpacing: '0.05em' }}>
              {item}
            </span>
          ))}
        </motion.div>
      </div>

      {/* Bento Grid */}
      <section id="features-section" style={{ padding: '100px 6vw' }}>
        <div style={{ maxWidth: 1200, margin: '0 auto' }}>
          <motion.div initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }}
            style={{ marginBottom: 56, textAlign: 'center' }}>
            <div style={{ fontSize: 11, color: '#00d4ff', fontFamily: 'monospace', letterSpacing: '0.15em', textTransform: 'uppercase', marginBottom: 14 }}>
              CAPABILITIES
            </div>
            <h2 style={{ fontSize: 'clamp(1.8rem, 3.5vw, 2.8rem)', fontWeight: 800, color: '#fff', lineHeight: 1.1, marginBottom: 14 }}>
              Every tool a clinical team needs,<br />
              <span style={{ color: '#00d4ff' }}>built into one platform.</span>
            </h2>
            <p style={{ fontSize: 15, color: 'rgba(255,255,255,0.4)', maxWidth: 520, margin: '0 auto' }}>
              From real-time vital monitoring to autonomous AI agents — NovaTwin covers the full clinical decision loop.
            </p>
          </motion.div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 14, gridAutoRows: 'auto' }}>
            {BENTO.map((item, i) => <BentoCard key={i} item={item} index={i} />)}
          </div>
        </div>
      </section>

      {/* How it works */}
      <section style={{ padding: '80px 6vw', background: 'rgba(0,212,255,0.02)', borderTop: '1px solid rgba(255,255,255,0.05)' }}>
        <div style={{ maxWidth: 1100, margin: '0 auto', display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 80, alignItems: 'center' }}>
          <div>
            <div style={{ fontSize: 11, color: '#00d4ff', fontFamily: 'monospace', letterSpacing: '0.15em', textTransform: 'uppercase', marginBottom: 14 }}>HOW IT WORKS</div>
            <h2 style={{ fontSize: 'clamp(1.8rem, 3vw, 2.4rem)', fontWeight: 800, color: '#fff', marginBottom: 8 }}>
              From raw vitals to<br /><span style={{ color: '#00d4ff' }}>clinical action in seconds.</span>
            </h2>
            <p style={{ fontSize: 14, color: 'rgba(255,255,255,0.4)', lineHeight: 1.7, marginBottom: 32 }}>
              NovaTwin's pipeline ingests live ICU streams and produces actionable predictions before any clinician can manually review the data.
            </p>
            <button onClick={() => navigate('/login')}
              style={{ padding: '12px 28px', background: 'transparent', border: '1px solid rgba(0,212,255,0.4)', borderRadius: 8, color: '#00d4ff', fontWeight: 600, fontSize: 14, cursor: 'pointer' }}>
              See it live →
            </button>
          </div>
          <div>
            <StepItem num="01" title="Real-Time Vital Ingestion" color="#00d4ff" delay={0}
              desc="WebSocket streams deliver heart rate, blood pressure, glucose, and inflammation markers every 5 seconds from the ICU monitoring system." />
            <StepItem num="02" title="TFT Risk Prediction" color="#818cf8" delay={0.1}
              desc="A 2.1M parameter Temporal Fusion Transformer processes the last 24 hours of vitals and produces an interpretable sepsis risk score with attention weights." />
            <StepItem num="03" title="Phenotype Classification" color="#34d399" delay={0.2}
              desc="The patient is automatically classified into one of 4 sepsis phenotypes (α/β/γ/δ), enabling personalised treatment protocols." />
            <StepItem num="04" title="AI Agent Recommendation" color="#fbbf24" delay={0.3}
              desc="The autonomous clinical agent synthesises predictions, medical literature, and counterfactual analysis into a single actionable recommendation." />
          </div>
        </div>
      </section>

      {/* Model metrics banner */}
      <section style={{ padding: '80px 6vw', borderTop: '1px solid rgba(255,255,255,0.05)' }}>
        <div style={{ maxWidth: 1100, margin: '0 auto' }}>
          <motion.div initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }}
            style={{ textAlign: 'center', marginBottom: 48 }}>
            <h2 style={{ fontSize: 'clamp(1.8rem, 3vw, 2.4rem)', fontWeight: 800, color: '#fff' }}>
              Real data. Real metrics. <span style={{ color: '#00d4ff' }}>Real results.</span>
            </h2>
          </motion.div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 2 }}>
            {[
              { v: '0.9199', l: 'Sepsis AUC', sub: 'TFT cross-validated', color: '#00d4ff' },
              { v: '97.2%', l: 'Recall', sub: 'Sensitivity · catches almost all cases', color: '#34d399' },
              { v: '70,785', l: 'Training Samples', sub: 'Real PhysioNet ICU data', color: '#818cf8' },
              { v: '6h', l: 'Earlier Detection', sub: 'vs standard clinical review', color: '#fbbf24' },
            ].map((m, i) => (
              <motion.div key={i} initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ delay: i * 0.1 }}
                style={{ padding: '32px 24px', background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.07)', borderRadius: i === 0 ? '12px 0 0 12px' : i === 3 ? '0 12px 12px 0' : 0 }}>
                <div style={{ fontSize: '2.2rem', fontWeight: 900, color: m.color, fontFamily: 'monospace', lineHeight: 1, marginBottom: 8 }}>{m.v}</div>
                <div style={{ fontSize: 14, fontWeight: 700, color: '#fff', marginBottom: 4 }}>{m.l}</div>
                <div style={{ fontSize: 12, color: 'rgba(255,255,255,0.35)' }}>{m.sub}</div>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA section */}
      <section style={{ padding: '100px 6vw', textAlign: 'center', position: 'relative', overflow: 'hidden' }}>
        <div style={{ position: 'absolute', top: '50%', left: '50%', transform: 'translate(-50%,-50%)', width: 600, height: 600, borderRadius: '50%', background: 'radial-gradient(circle, rgba(0,212,255,0.06), transparent 70%)', pointerEvents: 'none' }} />
        <motion.div initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }}>
          <div style={{ fontSize: 11, color: '#00d4ff', fontFamily: 'monospace', letterSpacing: '0.15em', textTransform: 'uppercase', marginBottom: 16 }}>GET STARTED</div>
          <h2 style={{ fontSize: 'clamp(2rem, 4vw, 3.2rem)', fontWeight: 900, color: '#fff', lineHeight: 1.1, marginBottom: 20 }}>
            Ready to give your ICU<br />an AI copilot?
          </h2>
          <p style={{ fontSize: 15, color: 'rgba(255,255,255,0.4)', marginBottom: 36, maxWidth: 440, margin: '0 auto 36px' }}>
            Sign in and explore the full platform. No setup required — demo data loaded automatically.
          </p>
          <div style={{ display: 'flex', gap: 12, justifyContent: 'center', flexWrap: 'wrap' }}>
            <button onClick={() => navigate('/login')}
              style={{ padding: '16px 40px', borderRadius: 8, border: 'none', cursor: 'pointer', background: 'linear-gradient(135deg, #00d4ff, #0080ff)', color: '#000', fontWeight: 800, fontSize: 15, boxShadow: '0 0 40px rgba(0,212,255,0.3)' }}>
              Enter Command Center →
            </button>
            <button onClick={() => navigate('/login')}
              style={{ padding: '16px 32px', borderRadius: 8, cursor: 'pointer', background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.12)', color: 'rgba(255,255,255,0.7)', fontWeight: 600, fontSize: 14 }}>
              View API Docs ↗
            </button>
          </div>
        </motion.div>
      </section>

    </div>
  )
}
