import { Canvas, useFrame } from '@react-three/fiber'
import { Html, OrbitControls } from '@react-three/drei'
import { EffectComposer, Bloom } from '@react-three/postprocessing'
import { useRef, useMemo, useState } from 'react'
import * as THREE from 'three'

/* ── Flowing Particles along circulatory path ── */
function CirculatoryParticles({ count = 80, risk = 0.5 }) {
  const points = useRef()
  const color = risk > 0.7 ? '#fb7185' : risk > 0.45 ? '#fbbf24' : '#34d399'

  const positionsRef = useRef(null)
  const velocitiesRef = useRef(null)

  if (!positionsRef.current) {
    const pos = new Float32Array(count * 3)
    const vel = new Float32Array(count)
    for (let i = 0; i < count; i++) {
      pos[i * 3]     = (Math.random() - 0.5) * 0.6
      pos[i * 3 + 1] = (Math.random() - 0.5) * 2.2
      pos[i * 3 + 2] = (Math.random() - 0.5) * 0.3
      vel[i] = 0.008 + Math.random() * 0.012
    }
    positionsRef.current = pos
    velocitiesRef.current = vel
  }
  const positions = positionsRef.current
  const velocities = velocitiesRef.current

  useFrame(() => {
    if (!points.current) return
    const pos = points.current.geometry.attributes.position.array
    const vel = velocitiesRef.current
    for (let i = 0; i < count; i++) {
      pos[i * 3 + 1] += vel[i]
      if (pos[i * 3 + 1] > 1.2) pos[i * 3 + 1] = -1.2
    }
    points.current.geometry.attributes.position.needsUpdate = true
  })

  return (
    <points ref={points}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
      </bufferGeometry>
      <pointsMaterial size={0.022} color={color} transparent opacity={0.8} sizeAttenuation />
    </points>
  )
}

/* ── Heart — pulsing organ ── */
function Heart({ risk }) {
  const mesh = useRef()
  const glow = risk > 0.7 ? '#fb7185' : '#f87171'
  useFrame((state) => {
    const pulse = 1 + Math.sin(state.clock.elapsedTime * 4.5) * 0.12
    mesh.current.scale.setScalar(pulse)
  })
  return (
    <mesh ref={mesh} position={[0.12, 0.72, 0.18]}>
      <sphereGeometry args={[0.1, 12, 12]} />
      <meshStandardMaterial color={glow} emissive={glow} emissiveIntensity={risk > 0.7 ? 3 : 1.5} transparent opacity={0.95} />
    </mesh>
  )
}

/* ── Lungs — breathing animation ── */
function Lung({ side, risk }) {
  const mesh = useRef()
  const color = risk > 0.7 ? '#a78bfa' : '#818cf8'
  useFrame((state) => {
    const breath = 1 + Math.sin(state.clock.elapsedTime * 1.2) * 0.06
    mesh.current.scale.y = breath
  })
  return (
    <mesh ref={mesh} position={[side * 0.22, 0.62, 0.05]}>
      <capsuleGeometry args={[0.09, 0.28, 6, 8]} />
      <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.8} transparent opacity={0.5} />
    </mesh>
  )
}

/* ── Brain activity ── */
function Brain({ risk }) {
  const mesh = useRef()
  const color = risk > 0.7 ? '#fbbf24' : '#a78bfa'
  useFrame((state) => {
    const flicker = 0.6 + Math.sin(state.clock.elapsedTime * 8 + Math.random() * 0.2) * 0.4
    mesh.current.material.emissiveIntensity = flicker
  })
  return (
    <mesh ref={mesh} position={[0, 1.52, 0]}>
      <sphereGeometry args={[0.22, 16, 12]} />
      <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.8} transparent opacity={0.35} wireframe={false} />
    </mesh>
  )
}

/* ── Kidney ── */
function Kidney({ side, risk }) {
  const color = risk > 0.6 ? '#fbbf24' : '#38bdf8'
  return (
    <mesh position={[side * 0.2, 0.25, 0.05]}>
      <capsuleGeometry args={[0.06, 0.12, 4, 8]} />
      <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.6} transparent opacity={0.65} />
    </mesh>
  )
}

/* ── Full Body with all organs ── */
function DigitalBody({ risk, rotate }) {
  const group = useRef()
  useFrame((state) => {
    if (rotate) group.current.rotation.y = state.clock.elapsedTime * 0.25
    group.current.position.y = Math.sin(state.clock.elapsedTime * 0.5) * 0.04
  })

  const bodyColor = risk > 0.7 ? '#fb7185' : risk > 0.45 ? '#fbbf24' : '#818cf8'
  const skinOpacity = 0.12

  return (
    <group ref={group}>
      {/* Head */}
      <mesh position={[0, 1.52, 0]}>
        <sphereGeometry args={[0.24, 20, 16]} />
        <meshStandardMaterial color={bodyColor} transparent opacity={skinOpacity} wireframe />
      </mesh>

      {/* Neck */}
      <mesh position={[0, 1.22, 0]}>
        <cylinderGeometry args={[0.08, 0.1, 0.2, 8]} />
        <meshStandardMaterial color={bodyColor} transparent opacity={skinOpacity} wireframe />
      </mesh>

      {/* Torso */}
      <mesh position={[0, 0.55, 0]}>
        <boxGeometry args={[0.52, 0.9, 0.26]} />
        <meshStandardMaterial color={bodyColor} transparent opacity={skinOpacity} wireframe />
      </mesh>

      {/* Pelvis */}
      <mesh position={[0, 0.02, 0]}>
        <boxGeometry args={[0.42, 0.22, 0.22]} />
        <meshStandardMaterial color={bodyColor} transparent opacity={skinOpacity} wireframe />
      </mesh>

      {/* Left arm */}
      <mesh position={[-0.38, 0.6, 0]} rotation={[0, 0, 0.18]}>
        <capsuleGeometry args={[0.07, 0.7, 4, 8]} />
        <meshStandardMaterial color={bodyColor} transparent opacity={skinOpacity} wireframe />
      </mesh>
      {/* Left forearm */}
      <mesh position={[-0.46, 0.1, 0]} rotation={[0, 0, 0.3]}>
        <capsuleGeometry args={[0.055, 0.5, 4, 8]} />
        <meshStandardMaterial color={bodyColor} transparent opacity={skinOpacity} wireframe />
      </mesh>

      {/* Right arm */}
      <mesh position={[0.38, 0.6, 0]} rotation={[0, 0, -0.18]}>
        <capsuleGeometry args={[0.07, 0.7, 4, 8]} />
        <meshStandardMaterial color={bodyColor} transparent opacity={skinOpacity} wireframe />
      </mesh>
      {/* Right forearm */}
      <mesh position={[0.46, 0.1, 0]} rotation={[0, 0, -0.3]}>
        <capsuleGeometry args={[0.055, 0.5, 4, 8]} />
        <meshStandardMaterial color={bodyColor} transparent opacity={skinOpacity} wireframe />
      </mesh>

      {/* Left leg */}
      <mesh position={[-0.16, -0.55, 0]}>
        <capsuleGeometry args={[0.09, 0.75, 4, 8]} />
        <meshStandardMaterial color={bodyColor} transparent opacity={skinOpacity} wireframe />
      </mesh>
      <mesh position={[-0.17, -1.18, 0]}>
        <capsuleGeometry args={[0.075, 0.55, 4, 8]} />
        <meshStandardMaterial color={bodyColor} transparent opacity={skinOpacity} wireframe />
      </mesh>

      {/* Right leg */}
      <mesh position={[0.16, -0.55, 0]}>
        <capsuleGeometry args={[0.09, 0.75, 4, 8]} />
        <meshStandardMaterial color={bodyColor} transparent opacity={skinOpacity} wireframe />
      </mesh>
      <mesh position={[0.17, -1.18, 0]}>
        <capsuleGeometry args={[0.075, 0.55, 4, 8]} />
        <meshStandardMaterial color={bodyColor} transparent opacity={skinOpacity} wireframe />
      </mesh>

      {/* Organs */}
      <Brain risk={risk} />
      <Heart risk={risk} />
      <Lung side={-1} risk={risk} />
      <Lung side={1} risk={risk} />
      <Kidney side={-1} risk={risk} />
      <Kidney side={1} risk={risk} />

      {/* Spine glow */}
      <mesh position={[0, 0.4, -0.08]}>
        <cylinderGeometry args={[0.02, 0.02, 1.4, 6]} />
        <meshStandardMaterial color={bodyColor} emissive={bodyColor} emissiveIntensity={1} transparent opacity={0.6} />
      </mesh>

      {/* Circulatory particles */}
      <CirculatoryParticles risk={risk} />
    </group>
  )
}

/* ── Floating Data Labels in 3D space ── */
function DataLabel({ position, label, value, color }) {
  return (
    <Html position={position} style={{ pointerEvents: 'none' }}>
      <div style={{
        background: 'rgba(13,17,23,0.92)',
        border: `1px solid ${color}40`,
        borderRadius: '6px',
        padding: '5px 10px',
        fontSize: '11px',
        fontFamily: 'JetBrains Mono, monospace',
        whiteSpace: 'nowrap',
        lineHeight: 1.4,
        boxShadow: `0 0 12px ${color}20`,
      }}>
        <div style={{ color: '#6e7681', fontSize: '9px', textTransform: 'uppercase', letterSpacing: '0.06em' }}>{label}</div>
        <div style={{ color, fontWeight: '600' }}>{value}</div>
      </div>
    </Html>
  )
}

/* ── Background particles ── */
function BackgroundField({ count = 600 }) {
  const mesh = useRef()
  const positions = useMemo(() => {
    const arr = new Float32Array(count * 3)
    for (let i = 0; i < count; i++) {
      arr[i * 3]     = (Math.random() - 0.5) * 22
      arr[i * 3 + 1] = (Math.random() - 0.5) * 22
      arr[i * 3 + 2] = (Math.random() - 0.5) * 16
    }
    return arr
  }, [count])
  useFrame((s) => { mesh.current.rotation.y = s.clock.elapsedTime * 0.025 })
  return (
    <points ref={mesh}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
      </bufferGeometry>
      <pointsMaterial size={0.03} color="#818cf8" transparent opacity={0.25} sizeAttenuation />
    </points>
  )
}

/* ── Orbit rings ── */
function OrbitRing({ radius, speed, tilt, color }) {
  const mesh = useRef()
  useFrame((s) => { mesh.current.rotation.z = s.clock.elapsedTime * speed })
  return (
    <mesh ref={mesh} rotation={[tilt, 0, 0]}>
      <torusGeometry args={[radius, 0.004, 6, 100]} />
      <meshBasicMaterial color={color} transparent opacity={0.2} />
    </mesh>
  )
}

/* ── Main exported component ── */
export function DigitalTwin({ risk = 0.5, vitals = null, rotate = true, showLabels = true, height = '100%' }) {
  const riskColor = risk > 0.7 ? '#fb7185' : risk > 0.45 ? '#fbbf24' : '#34d399'

  return (
    <div style={{ width: '100%', height, position: 'relative', background: '#06080f' }}>
      <Canvas camera={{ position: [0, 0.5, 4.5], fov: 52 }} gl={{ antialias: true }} dpr={[1, 1.5]}
        onCreated={({ gl }) => {
          gl.domElement.addEventListener('webglcontextlost', (e) => e.preventDefault(), false)
        }}>
        <color attach="background" args={['#06080f']} />
        <ambientLight intensity={0.3} />
        <pointLight position={[0, 3, 3]} color="#818cf8" intensity={4} />
        <pointLight position={[-3, 0, 2]} color={riskColor} intensity={2} />
        <pointLight position={[3, -1, -1]} color="#38bdf8" intensity={1} />

        <BackgroundField />
        <OrbitRing radius={1.9} speed={0.2} tilt={Math.PI / 6} color="#818cf8" />
        <OrbitRing radius={2.4} speed={-0.15} tilt={Math.PI / 3} color={riskColor} />
        <OrbitRing radius={2.9} speed={0.1} tilt={Math.PI / 8} color="#38bdf8" />

        <DigitalBody risk={risk} rotate={rotate} />

        {showLabels && vitals && (
          <>
            <DataLabel position={[-2, 1.1, 0]} label="Heart Rate" value={`${vitals.hr} bpm`} color="#fb7185" />
            <DataLabel position={[2, 0.8, 0]}  label="Blood Pressure" value={`${vitals.bp} mmHg`} color="#818cf8" />
            <DataLabel position={[-2, -0.2, 0]} label="Glucose" value={`${vitals.glucose} mg/dL`} color="#fbbf24" />
            <DataLabel position={[2, -0.4, 0]}  label="Inflammation" value={`${vitals.inflammation} U/L`} color="#a78bfa" />
          </>
        )}

        <EffectComposer>
          <Bloom luminanceThreshold={0.2} luminanceSmoothing={0.9} intensity={1.2} />
        </EffectComposer>
      </Canvas>
    </div>
  )
}

/* ── Compact version for patient cards ── */
export function MiniTwin({ risk = 0.3, size = 120 }) {
  const color = risk > 0.7 ? '#fb7185' : risk > 0.45 ? '#fbbf24' : '#34d399'
  return (
    <div style={{ width: size, height: size, background: '#06080f', borderRadius: 8 }}>
      <Canvas camera={{ position: [0, 0.3, 3.5], fov: 45 }} gl={{ antialias: true }} dpr={[1, 1.5]}
        onCreated={({ gl }) => {
          gl.domElement.addEventListener('webglcontextlost', (e) => e.preventDefault(), false)
        }}>
        <color attach="background" args={['#06080f']} />
        <ambientLight intensity={0.4} />
        <pointLight position={[2, 2, 2]} color={color} intensity={5} />
        <DigitalBody risk={risk} rotate />
        <EffectComposer>
          <Bloom luminanceThreshold={0.15} intensity={1.5} />
        </EffectComposer>
      </Canvas>
    </div>
  )
}

/* ── Landing hero version ── */
export function HeroTwin() {
  return (
    <div style={{ width: '100%', height: '100%', position: 'absolute', inset: 0 }}>
      <Canvas camera={{ position: [0, 0.5, 5.5], fov: 50 }} gl={{ antialias: true }} dpr={[1, 1.5]}
        onCreated={({ gl }) => {
          gl.domElement.addEventListener('webglcontextlost', (e) => e.preventDefault(), false)
        }}>
        <color attach="background" args={['#00010a']} />
        <ambientLight intensity={0.15} />
        <pointLight position={[0, 4, 4]} color="#00d4ff" intensity={6} />
        <pointLight position={[-4, 0, 2]} color="#0080ff" intensity={4} />
        <pointLight position={[4, -2, -2]} color="#00d4ff" intensity={2} />
        <BackgroundField count={800} />
        <OrbitRing radius={2.2} speed={0.18} tilt={Math.PI / 5} color="#00d4ff" />
        <OrbitRing radius={2.8} speed={-0.12} tilt={Math.PI / 2.5} color="#0060ff" />
        <OrbitRing radius={3.4} speed={0.08} tilt={Math.PI / 7} color="#00d4ff" />
        <DigitalBody risk={0.45} rotate />
        <EffectComposer>
          <Bloom luminanceThreshold={0.08} luminanceSmoothing={0.95} intensity={2.2} />
        </EffectComposer>
      </Canvas>
    </div>
  )
}
