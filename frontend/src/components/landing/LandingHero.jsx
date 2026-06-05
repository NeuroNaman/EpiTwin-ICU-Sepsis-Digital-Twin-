import { useEffect, useState, useRef } from 'react'
import { motion, useScroll, useTransform } from 'framer-motion'
import { useNavigate } from 'react-router-dom'
import { HeroTwin } from '../three/DigitalTwin'

const WORDS = ['Sepsis', 'Cardiac Events', 'Organ Failure', 'Critical Deterioration']

function RotatingWord() {
  const [idx, setIdx] = useState(0)
  const [visible, setVisible] = useState(true)
  useEffect(() => {
    const t = setInterval(() => {
      setVisible(false)
      setTimeout(() => { setIdx(i => (i + 1) % WORDS.length); setVisible(true) }, 400)
    }, 2800)
    return () => clearInterval(t)
  }, [])
  return (
    <motion.span
      animate={{ opacity: visible ? 1 : 0, y: visible ? 0 : -10 }}
      transition={{ duration: 0.35 }}
      style={{ color: '#00d4ff', display: 'inline-block' }}
    >
      {WORDS[idx]}
    </motion.span>
  )
}

function TypedTerminal() {
  const lines = [
    '> Initializing NovaTwin AI engine…',
    '> Loading TFT model [AUC: 0.9199]…',
    '> Connecting to 6,435 patient streams…',
    '> Sepsis alert threshold: 0.70 · Active',
    '> System nominal. All engines online ✓',
  ]
  const [done, setDone] = useState([])
  const [cur, setCur] = useState(0)
  const [chars, setChars] = useState(0)

  useEffect(() => {
    if (cur >= lines.length) return
    const target = lines[cur]
    if (chars < target.length) {
      const t = setTimeout(() => setChars(c => c + 1), 28)
      return () => clearTimeout(t)
    }
    const t = setTimeout(() => {
      setDone(d => [...d, target])
      setCur(c => c + 1)
      setChars(0)
    }, 500)
    return () => clearTimeout(t)
  }, [chars, cur])

  return (
    <div style={{
      fontFamily: 'JetBrains Mono, monospace', fontSize: '12px',
      background: 'rgba(0,0,0,0.6)', border: '1px solid rgba(0,212,255,0.2)',
      borderRadius: 8, padding: '16px 20px', minHeight: 110,
      backdropFilter: 'blur(8px)',
    }}>
      {done.map((l, i) => (
        <div key={i} style={{ color: 'rgba(0,212,255,0.6)', marginBottom: 4 }}>{l}</div>
      ))}
      {cur < lines.length && (
        <div style={{ color: '#00d4ff' }}>
          {lines[cur].slice(0, chars)}<span style={{ opacity: Math.sin(Date.now()/300) > 0 ? 1 : 0 }}>█</span>
        </div>
      )}
    </div>
  )
}

function FloatingMetric({ label, value, unit, delay, x, y }) {
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.8 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ delay, duration: 0.5 }}
      style={{
        position: 'absolute', left: x, top: y,
        background: 'rgba(0,0,0,0.75)', backdropFilter: 'blur(12px)',
        border: '1px solid rgba(0,212,255,0.25)', borderRadius: 10,
        padding: '10px 16px', zIndex: 5, pointerEvents: 'none',
      }}
    >
      <div style={{ fontSize: 9, color: 'rgba(0,212,255,0.6)', textTransform: 'uppercase', letterSpacing: '0.1em', fontFamily: 'monospace', marginBottom: 3 }}>{label}</div>
      <div style={{ fontSize: 18, fontWeight: 800, color: '#00d4ff', fontFamily: 'monospace', lineHeight: 1 }}>
        {value}<span style={{ fontSize: 11, marginLeft: 3, color: 'rgba(0,212,255,0.6)' }}>{unit}</span>
      </div>
    </motion.div>
  )
}

export default function LandingHero({ scrollRef }) {
  const navigate = useNavigate()
  const { scrollYProgress } = useScroll({ target: scrollRef, offset: ['start start', 'end start'] })
  const textY = useTransform(scrollYProgress, [0, 1], [0, -120])
  const opacity = useTransform(scrollYProgress, [0, 0.5], [1, 0])

  return (
    <section style={{ position: 'relative', height: '100vh', overflow: 'hidden', display: 'flex', alignItems: 'center' }}>
      {/* Full background 3D twin */}
      <div style={{ position: 'absolute', inset: 0, zIndex: 0 }}>
        <HeroTwin />
      </div>

      {/* Dark gradient overlay — left heavy */}
      <div style={{
        position: 'absolute', inset: 0, zIndex: 1,
        background: 'linear-gradient(105deg, rgba(0,1,10,0.97) 0%, rgba(0,1,10,0.85) 40%, rgba(0,1,10,0.3) 70%, transparent 100%)',
      }} />

      {/* Scan line effect */}
      <div style={{
        position: 'absolute', inset: 0, zIndex: 2, pointerEvents: 'none',
        backgroundImage: 'repeating-linear-gradient(0deg, transparent, transparent 2px, rgba(0,212,255,0.015) 2px, rgba(0,212,255,0.015) 4px)',
      }} />

      {/* Floating metrics on right side */}
      <FloatingMetric label="Sepsis AUC" value="0.9199" unit="" delay={1.2} x="62%" y="18%" />
      <FloatingMetric label="Heart Rate" value="112" unit="bpm" delay={1.5} x="70%" y="42%" />
      <FloatingMetric label="Risk Score" value="84" unit="%" delay={1.8} x="58%" y="65%" />
      <FloatingMetric label="Patients Live" value="6,435" unit="" delay={2.0} x="72%" y="75%" />

      {/* Main content */}
      <motion.div style={{ y: textY, opacity, position: 'relative', zIndex: 3, padding: '0 6vw', maxWidth: 680 }}>
        {/* Live badge */}
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}
          style={{ display: 'inline-flex', alignItems: 'center', gap: 8, padding: '6px 14px',
            background: 'rgba(0,212,255,0.08)', border: '1px solid rgba(0,212,255,0.25)',
            borderRadius: 20, marginBottom: 28 }}>
          <motion.div animate={{ scale: [1, 1.5, 1], opacity: [1, 0.4, 1] }} transition={{ duration: 1.5, repeat: Infinity }}
            style={{ width: 6, height: 6, borderRadius: '50%', background: '#00d4ff' }} />
          <span style={{ fontSize: 11, fontWeight: 700, color: '#00d4ff', letterSpacing: '0.12em', fontFamily: 'monospace' }}>
            LIVE · ICU INTELLIGENCE ACTIVE
          </span>
        </motion.div>

        {/* Headline */}
        <motion.h1 initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, delay: 0.15 }}
          style={{ fontSize: 'clamp(2.8rem, 5.5vw, 4.8rem)', fontWeight: 900, lineHeight: 1.05,
            letterSpacing: '-0.03em', marginBottom: 16, color: '#fff' }}>
          Predict{' '}
          <RotatingWord />
          <br />
          <span style={{ color: 'rgba(255,255,255,0.5)' }}>6 Hours Early.</span>
        </motion.h1>

        <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.4 }}
          style={{ fontSize: 16, color: 'rgba(255,255,255,0.55)', lineHeight: 1.8, marginBottom: 28, maxWidth: 480 }}>
          NovaTwin is the world's first AI-native ICU command center — combining a real-time 3D digital twin, 
          Temporal Fusion Transformer, and autonomous clinical agents trained on PhysioNet real ICU data.
        </motion.p>

        {/* Terminal */}
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.6 }}
          style={{ marginBottom: 32 }}>
          <TypedTerminal />
        </motion.div>

        {/* CTAs */}
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.85 }}
          style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
          <button onClick={() => navigate('/login')}
            style={{
              padding: '14px 32px', borderRadius: 8, border: 'none', cursor: 'pointer',
              background: 'linear-gradient(135deg, #00d4ff, #0080ff)',
              color: '#000', fontWeight: 800, fontSize: 15, letterSpacing: '-0.01em',
              boxShadow: '0 0 30px rgba(0,212,255,0.35)',
              transition: 'all 0.2s',
            }}
            onMouseEnter={e => e.target.style.boxShadow = '0 0 50px rgba(0,212,255,0.6)'}
            onMouseLeave={e => e.target.style.boxShadow = '0 0 30px rgba(0,212,255,0.35)'}
          >
            Enter Command Center →
          </button>
          <button onClick={() => document.getElementById('features-section')?.scrollIntoView({ behavior: 'smooth' })}
            style={{
              padding: '14px 28px', borderRadius: 8, cursor: 'pointer', fontWeight: 600, fontSize: 14,
              background: 'rgba(255,255,255,0.06)', border: '1px solid rgba(255,255,255,0.15)',
              color: 'rgba(255,255,255,0.8)', backdropFilter: 'blur(8px)', transition: 'all 0.2s',
            }}
            onMouseEnter={e => { e.target.style.background = 'rgba(255,255,255,0.12)'; e.target.style.borderColor = 'rgba(0,212,255,0.4)' }}
            onMouseLeave={e => { e.target.style.background = 'rgba(255,255,255,0.06)'; e.target.style.borderColor = 'rgba(255,255,255,0.15)' }}
          >
            Explore Features ↓
          </button>
        </motion.div>

        {/* Stats row */}
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 1.1 }}
          style={{ display: 'flex', gap: 36, marginTop: 44, paddingTop: 28, borderTop: '1px solid rgba(255,255,255,0.08)' }}>
          {[
            { v: '6,435', l: 'Patients' }, { v: '0.92', l: 'AUC Score' }, { v: '6h', l: 'Earlier Detection' }, { v: '97%', l: 'Recall' }
          ].map(s => (
            <div key={s.l}>
              <div style={{ fontSize: '1.6rem', fontWeight: 800, color: '#00d4ff', fontFamily: 'monospace', lineHeight: 1 }}>{s.v}</div>
              <div style={{ fontSize: 11, color: 'rgba(255,255,255,0.35)', marginTop: 4, textTransform: 'uppercase', letterSpacing: '0.06em' }}>{s.l}</div>
            </div>
          ))}
        </motion.div>
      </motion.div>

      {/* Scroll indicator */}
      <motion.div animate={{ y: [0, 10, 0] }} transition={{ duration: 2, repeat: Infinity }}
        style={{ position: 'absolute', bottom: 32, left: '50%', transform: 'translateX(-50%)', zIndex: 3,
          display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6 }}>
        <div style={{ fontSize: 10, color: 'rgba(255,255,255,0.3)', letterSpacing: '0.15em', textTransform: 'uppercase' }}>Scroll</div>
        <div style={{ width: 1, height: 40, background: 'linear-gradient(to bottom, rgba(0,212,255,0.6), transparent)' }} />
      </motion.div>
    </section>
  )
}
