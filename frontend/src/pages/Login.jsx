import { useState, useRef, useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import { Canvas, useFrame } from '@react-three/fiber'
import { EffectComposer, Bloom } from '@react-three/postprocessing'
import { useStore } from '../store/useStore'

/* Neural-net style floating nodes */
function NeuralField() {
  const mesh = useRef()
  const linesRef = useRef()

  const { nodes, linePositions } = useMemo(() => {
    const count = 120
    const nodeArr = new Float32Array(count * 3)
    const lineArr = []
    const pts = []

    for (let i = 0; i < count; i++) {
      const x = (Math.random() - 0.5) * 22
      const y = (Math.random() - 0.5) * 16
      const z = (Math.random() - 0.5) * 8
      nodeArr[i * 3] = x; nodeArr[i * 3 + 1] = y; nodeArr[i * 3 + 2] = z
      pts.push([x, y, z])
    }

    // Connect nearby nodes
    for (let i = 0; i < count; i++) {
      for (let j = i + 1; j < count; j++) {
        const dx = pts[i][0] - pts[j][0], dy = pts[i][1] - pts[j][1], dz = pts[i][2] - pts[j][2]
        const dist = Math.sqrt(dx * dx + dy * dy + dz * dz)
        if (dist < 5.5) {
          lineArr.push(pts[i][0], pts[i][1], pts[i][2])
          lineArr.push(pts[j][0], pts[j][1], pts[j][2])
        }
      }
    }
    return { nodes: nodeArr, linePositions: new Float32Array(lineArr) }
  }, [])

  useFrame((s) => {
    const t = s.clock.elapsedTime
    mesh.current.rotation.y = t * 0.025
    mesh.current.rotation.x = Math.sin(t * 0.01) * 0.08
    if (linesRef.current) {
      linesRef.current.rotation.y = t * 0.025
      linesRef.current.rotation.x = Math.sin(t * 0.01) * 0.08
    }
  })

  return (
    <>
      {/* Connection lines */}
      <lineSegments ref={linesRef}>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" args={[linePositions, 3]} />
        </bufferGeometry>
        <lineBasicMaterial color="#818cf8" transparent opacity={0.08} />
      </lineSegments>
      {/* Nodes */}
      <points ref={mesh}>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" args={[nodes, 3]} />
        </bufferGeometry>
        <pointsMaterial size={0.06} color="#818cf8" transparent opacity={0.5} sizeAttenuation />
      </points>
    </>
  )
}

/* Pulsing core orb */
function CoreOrb() {
  const mesh = useRef()
  const ring1 = useRef()
  const ring2 = useRef()
  useFrame((s) => {
    const t = s.clock.elapsedTime
    const pulse = 1 + Math.sin(t * 2.2) * 0.08
    mesh.current.scale.setScalar(pulse)
    ring1.current.rotation.z = t * 0.4
    ring2.current.rotation.z = -t * 0.28
    ring2.current.rotation.x = t * 0.15
  })
  return (
    <>
      <mesh ref={mesh} position={[2.5, 0, -1]}>
        <sphereGeometry args={[0.38, 24, 24]} />
        <meshStandardMaterial color="#818cf8" emissive="#818cf8" emissiveIntensity={2.5} transparent opacity={0.9} />
      </mesh>
      <mesh ref={ring1} position={[2.5, 0, -1]}>
        <torusGeometry args={[0.65, 0.006, 6, 80]} />
        <meshBasicMaterial color="#818cf8" transparent opacity={0.4} />
      </mesh>
      <mesh ref={ring2} position={[2.5, 0, -1]}>
        <torusGeometry args={[0.85, 0.004, 6, 80]} />
        <meshBasicMaterial color="#38bdf8" transparent opacity={0.25} />
      </mesh>
    </>
  )
}

export default function Login() {
  const [username, setUsername] = useState('admin')
  const [password, setPassword] = useState('adminpass')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [showPw, setShowPw] = useState(false)
  const { login } = useStore()
  const navigate = useNavigate()

  const handleLogin = async (e) => {
    e.preventDefault()
    setLoading(true); setError('')
    try {
      await login(username, password)
      navigate('/dashboard')
    } catch {
      setError('Invalid credentials — check username and password')
    } finally { setLoading(false) }
  }

  return (
    <div style={{ minHeight: '100vh', background: '#040508', display: 'flex', overflow: 'hidden', position: 'relative' }}>

      {/* 3D Background Canvas */}
      <div style={{ position: 'fixed', inset: 0, zIndex: 0 }}>
        <Canvas
          camera={{ position: [0, 0, 10], fov: 70 }}
          gl={{ antialias: true, alpha: false }}
          dpr={[1, 1.5]}
          onCreated={({ gl }) => {
            gl.domElement.addEventListener('webglcontextlost', (e) => e.preventDefault(), false)
          }}
        >
          <color attach="background" args={['#040508']} />
          <ambientLight intensity={0.1} />
          <pointLight position={[-4, 3, 4]} color="#818cf8" intensity={12} />
          <pointLight position={[6, -2, 2]} color="#38bdf8" intensity={6} />
          <NeuralField />
          <CoreOrb />
          <EffectComposer>
            <Bloom luminanceThreshold={0.2} luminanceSmoothing={0.9} intensity={1.6} />
          </EffectComposer>
        </Canvas>
      </div>

      {/* Gradient overlay left */}
      <div style={{
        position: 'fixed', inset: 0, zIndex: 1,
        background: 'linear-gradient(105deg, rgba(4,5,8,0.97) 0%, rgba(4,5,8,0.85) 38%, rgba(4,5,8,0.15) 65%, transparent 100%)',
        pointerEvents: 'none',
      }} />

      {/* Left brand panel */}
      <div style={{
        flex: '0 0 52%', display: 'flex', flexDirection: 'column', justifyContent: 'center',
        padding: '80px 72px', position: 'relative', zIndex: 2,
      }}>
        <motion.div initial={{ opacity: 0, x: -32 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}>

          {/* Logo */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 14, marginBottom: 56 }}>
            <div style={{
              width: 46, height: 46, borderRadius: 13,
              background: 'linear-gradient(135deg, #818cf8 0%, #a78bfa 100%)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              fontWeight: 900, fontSize: 20, color: 'white',
              boxShadow: '0 0 32px rgba(129,140,248,0.45), 0 0 0 1px rgba(129,140,248,0.2)',
            }}>N</div>
            <div>
              <div style={{ fontSize: '17px', fontWeight: 800, color: '#f8fafc', letterSpacing: '-0.02em' }}>NovaTwin</div>
              <div style={{ fontSize: '11px', color: '#4b5563', letterSpacing: '0.06em', textTransform: 'uppercase', marginTop: 1 }}>Enterprise ICU</div>
            </div>
          </div>

          {/* Headline */}
          <div style={{ marginBottom: 28 }}>
            <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.15, duration: 0.6 }}>
              <h1 style={{ fontSize: '3.2rem', fontWeight: 900, lineHeight: 1.05, letterSpacing: '-0.04em', color: '#f8fafc', marginBottom: 0 }}>
                ICU Intelligence
              </h1>
              <h1 style={{ fontSize: '3.2rem', fontWeight: 900, lineHeight: 1.05, letterSpacing: '-0.04em',
                background: 'linear-gradient(135deg, #818cf8 0%, #38bdf8 60%, #a78bfa 100%)',
                WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent',
                backgroundClip: 'text', margin: 0 }}>
                Command Center
              </h1>
            </motion.div>
          </div>

          <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.3, duration: 0.6 }}
            style={{ color: '#64748b', fontSize: '15px', lineHeight: 1.75, maxWidth: 400, marginBottom: 48 }}>
            Real-time sepsis prediction, digital twin monitoring, and AI-powered clinical decision support — built for the modern ICU.
          </motion.p>

          {/* Stats */}
          <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.45, duration: 0.6 }}>
            <div style={{ display: 'flex', gap: 32, marginBottom: 32 }}>
              {[['0.92', 'Model AUC', '#818cf8'], ['6,435', 'ICU Patients', '#38bdf8'], ['70K+', 'ICU Hours', '#a78bfa']].map(([v, l, c]) => (
                <div key={l}>
                  <div style={{ fontSize: '1.8rem', fontWeight: 800, fontFamily: 'monospace', color: c, lineHeight: 1 }}>{v}</div>
                  <div style={{ fontSize: '11px', color: '#4b5563', marginTop: 4, textTransform: 'uppercase', letterSpacing: '0.05em' }}>{l}</div>
                </div>
              ))}
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {[
                { icon: '◈', text: 'LSTM + TFT dual-model prediction engine' },
                { icon: '⬡', text: 'Sepsis subphenotype classification (α β γ δ)' },
                { icon: '✦', text: 'Groq-powered clinical AI with RAG reasoning' },
              ].map((f) => (
                <div key={f.text} style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '10px 14px',
                  background: 'rgba(129,140,248,0.04)', border: '1px solid rgba(129,140,248,0.1)',
                  borderRadius: 10, fontSize: '13px', color: '#94a3b8' }}>
                  <span style={{ color: '#818cf8', fontWeight: 700, fontSize: 14, flexShrink: 0 }}>{f.icon}</span>
                  {f.text}
                </div>
              ))}
            </div>
          </motion.div>
        </motion.div>
      </div>

      {/* Right — login form */}
      <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center',
        padding: '40px 60px 40px 20px', position: 'relative', zIndex: 2 }}>
        <motion.div initial={{ opacity: 0, y: 28 }} animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.65, delay: 0.2, ease: [0.22, 1, 0.36, 1] }}
          style={{ width: '100%', maxWidth: 420 }}>

          {/* Card */}
          <div style={{
            background: 'rgba(12,14,20,0.85)', backdropFilter: 'blur(24px)',
            border: '1px solid rgba(129,140,248,0.15)',
            borderRadius: 20, padding: '44px 40px',
            boxShadow: '0 32px 80px rgba(0,0,0,0.6), 0 0 0 1px rgba(129,140,248,0.08), inset 0 1px 0 rgba(255,255,255,0.04)',
          }}>
            {/* Header */}
            <div style={{ marginBottom: 32 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
                <div style={{ width: 8, height: 8, borderRadius: '50%', background: '#34d399',
                  boxShadow: '0 0 8px #34d399' }} />
                <span style={{ fontSize: '11px', color: '#34d399', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.08em' }}>
                  System Online
                </span>
              </div>
              <h2 style={{ fontSize: '1.5rem', fontWeight: 800, color: '#f8fafc', marginBottom: 6, letterSpacing: '-0.02em' }}>
                Sign in
              </h2>
              <p style={{ fontSize: '13px', color: '#475569' }}>
                Authenticate to access the ICU Command Center
              </p>
            </div>

            <form onSubmit={handleLogin}>
              {/* Username */}
              <div style={{ marginBottom: 16 }}>
                <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, color: '#64748b',
                  textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: 8 }}>
                  Username
                </label>
                <input
                  type="text"
                  value={username}
                  onChange={e => setUsername(e.target.value)}
                  placeholder="Enter username"
                  required
                  style={{
                    width: '100%', boxSizing: 'border-box', padding: '12px 16px',
                    background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(129,140,248,0.2)',
                    borderRadius: 10, color: '#f8fafc', fontSize: '14px', fontFamily: 'inherit',
                    outline: 'none', transition: 'border-color 0.2s',
                  }}
                  onFocus={e => e.target.style.borderColor = 'rgba(129,140,248,0.6)'}
                  onBlur={e => e.target.style.borderColor = 'rgba(129,140,248,0.2)'}
                />
              </div>

              {/* Password */}
              <div style={{ marginBottom: 24 }}>
                <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, color: '#64748b',
                  textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: 8 }}>
                  Password
                </label>
                <div style={{ position: 'relative' }}>
                  <input
                    type={showPw ? 'text' : 'password'}
                    value={password}
                    onChange={e => setPassword(e.target.value)}
                    placeholder="Enter password"
                    required
                    style={{
                      width: '100%', boxSizing: 'border-box', padding: '12px 44px 12px 16px',
                      background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(129,140,248,0.2)',
                      borderRadius: 10, color: '#f8fafc', fontSize: '14px', fontFamily: 'inherit',
                      outline: 'none', transition: 'border-color 0.2s',
                    }}
                    onFocus={e => e.target.style.borderColor = 'rgba(129,140,248,0.6)'}
                    onBlur={e => e.target.style.borderColor = 'rgba(129,140,248,0.2)'}
                  />
                  <button type="button" onClick={() => setShowPw(p => !p)}
                    style={{ position: 'absolute', right: 12, top: '50%', transform: 'translateY(-50%)',
                      background: 'none', border: 'none', cursor: 'pointer', color: '#475569', fontSize: 14, padding: 4 }}>
                    {showPw ? '◉' : '◎'}
                  </button>
                </div>
              </div>

              {/* Error */}
              <AnimatePresence>
                {error && (
                  <motion.div initial={{ opacity: 0, y: -6, height: 0 }} animate={{ opacity: 1, y: 0, height: 'auto' }}
                    exit={{ opacity: 0, height: 0 }}
                    style={{ padding: '10px 14px', marginBottom: 16,
                      background: 'rgba(251,113,133,0.08)', border: '1px solid rgba(251,113,133,0.2)',
                      borderRadius: 10, fontSize: '13px', color: '#fb7185', display: 'flex', gap: 8, alignItems: 'center' }}>
                    <span>⚠</span> {error}
                  </motion.div>
                )}
              </AnimatePresence>

              {/* Submit button */}
              <button
                type="submit"
                disabled={loading}
                style={{
                  width: '100%', padding: '13px', borderRadius: 12, border: 'none', cursor: loading ? 'wait' : 'pointer',
                  background: loading ? 'rgba(129,140,248,0.4)' : 'linear-gradient(135deg, #818cf8 0%, #a78bfa 100%)',
                  color: '#fff', fontSize: '15px', fontWeight: 700, fontFamily: 'inherit',
                  boxShadow: loading ? 'none' : '0 0 24px rgba(129,140,248,0.35)',
                  transition: 'all 0.2s', letterSpacing: '-0.01em',
                }}
                onMouseEnter={e => { if (!loading) e.target.style.transform = 'translateY(-1px)' }}
                onMouseLeave={e => { e.target.style.transform = 'translateY(0)' }}
              >
                {loading ? (
                  <span style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 8 }}>
                    <motion.span animate={{ rotate: 360 }} transition={{ duration: 1, repeat: Infinity, ease: 'linear' }}
                      style={{ display: 'inline-block' }}>◈</motion.span>
                    Authenticating…
                  </span>
                ) : 'Sign in →'}
              </button>
            </form>

            {/* Demo credentials */}
            <div style={{ marginTop: 24, padding: '12px 16px',
              background: 'rgba(129,140,248,0.06)', border: '1px solid rgba(129,140,248,0.12)',
              borderRadius: 10, display: 'flex', alignItems: 'center', gap: 10 }}>
              <span style={{ fontSize: '13px', color: '#475569' }}>Demo:</span>
              <code style={{ fontFamily: 'monospace', fontSize: '12px', color: '#818cf8', letterSpacing: '0.03em' }}>
                admin / adminpass
              </code>
            </div>
          </div>

          {/* Footer */}
          <div style={{ textAlign: 'center', marginTop: 20, fontSize: '11px', color: '#1e293b' }}>
            NovaTwin Enterprise · PhysioNet ICU Data · AUC 0.9199
          </div>
        </motion.div>
      </div>
    </div>
  )
}
