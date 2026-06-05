import { Canvas, useFrame } from '@react-three/fiber'
import { useRef, useMemo } from 'react'
import * as THREE from 'three'

function Particles({ count = 1200 }) {
  const mesh = useRef()
  const positions = useMemo(() => {
    const arr = new Float32Array(count * 3)
    for (let i = 0; i < count; i++) {
      arr[i * 3]     = (Math.random() - 0.5) * 20
      arr[i * 3 + 1] = (Math.random() - 0.5) * 20
      arr[i * 3 + 2] = (Math.random() - 0.5) * 20
    }
    return arr
  }, [count])

  useFrame((state) => {
    mesh.current.rotation.y = state.clock.elapsedTime * 0.04
    mesh.current.rotation.x = state.clock.elapsedTime * 0.02
  })

  return (
    <points ref={mesh}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
      </bufferGeometry>
      <pointsMaterial size={0.04} color="#00b4d8" transparent opacity={0.6} sizeAttenuation />
    </points>
  )
}

function DataRing({ radius, speed, color }) {
  const ring = useRef()
  useFrame((state) => {
    ring.current.rotation.z = state.clock.elapsedTime * speed
    ring.current.rotation.x = Math.sin(state.clock.elapsedTime * 0.3) * 0.3
  })
  return (
    <mesh ref={ring}>
      <torusGeometry args={[radius, 0.008, 8, 120]} />
      <meshBasicMaterial color={color} transparent opacity={0.4} />
    </mesh>
  )
}

function HoloCoreBody() {
  const group = useRef()
  useFrame((state) => {
    group.current.rotation.y = state.clock.elapsedTime * 0.4
    group.current.position.y = Math.sin(state.clock.elapsedTime * 0.6) * 0.15
  })
  return (
    <group ref={group}>
      {/* Head */}
      <mesh position={[0, 2.2, 0]}>
        <sphereGeometry args={[0.38, 16, 16]} />
        <meshStandardMaterial color="#00b4d8" transparent opacity={0.3} wireframe />
      </mesh>
      {/* Torso */}
      <mesh position={[0, 1.0, 0]}>
        <boxGeometry args={[0.7, 1.2, 0.3]} />
        <meshStandardMaterial color="#0096c7" transparent opacity={0.25} wireframe />
      </mesh>
      {/* Heart glow */}
      <mesh position={[0.15, 1.1, 0.18]}>
        <sphereGeometry args={[0.09, 8, 8]} />
        <meshStandardMaterial color="#ff006e" emissive="#ff006e" emissiveIntensity={2} transparent opacity={0.9} />
      </mesh>
      {/* Left arm */}
      <mesh position={[-0.55, 0.9, 0]} rotation={[0, 0, 0.3]}>
        <cylinderGeometry args={[0.1, 0.08, 1.0, 8]} />
        <meshStandardMaterial color="#00b4d8" transparent opacity={0.2} wireframe />
      </mesh>
      {/* Right arm */}
      <mesh position={[0.55, 0.9, 0]} rotation={[0, 0, -0.3]}>
        <cylinderGeometry args={[0.1, 0.08, 1.0, 8]} />
        <meshStandardMaterial color="#00b4d8" transparent opacity={0.2} wireframe />
      </mesh>
      {/* Left leg */}
      <mesh position={[-0.2, -0.3, 0]}>
        <cylinderGeometry args={[0.12, 0.09, 1.1, 8]} />
        <meshStandardMaterial color="#0077b6" transparent opacity={0.2} wireframe />
      </mesh>
      {/* Right leg */}
      <mesh position={[0.2, -0.3, 0]}>
        <cylinderGeometry args={[0.12, 0.09, 1.1, 8]} />
        <meshStandardMaterial color="#0077b6" transparent opacity={0.2} wireframe />
      </mesh>
      {/* Data nodes */}
      {[[-0.3,1.4,0],[0.3,1.4,0],[0,0.4,0],[0,-0.9,0]].map((pos, i) => (
        <mesh key={i} position={pos}>
          <octahedronGeometry args={[0.06]} />
          <meshStandardMaterial color="#00f5a0" emissive="#00f5a0" emissiveIntensity={1.5} />
        </mesh>
      ))}
    </group>
  )
}

export function HolographicHuman({ height = '100%' }) {
  return (
    <div style={{ width: '100%', height, position: 'absolute', inset: 0 }}>
      <Canvas camera={{ position: [0, 1, 5], fov: 50 }}>
        <ambientLight intensity={0.2} />
        <pointLight position={[0, 5, 5]} color="#00b4d8" intensity={2} />
        <pointLight position={[-5, 0, 0]} color="#9b5de5" intensity={0.8} />
        <Particles />
        <DataRing radius={1.8} speed={0.3} color="#00b4d8" />
        <DataRing radius={2.4} speed={-0.2} color="#9b5de5" />
        <DataRing radius={3.0} speed={0.15} color="#00f5a0" />
        <HoloCoreBody />
      </Canvas>
    </div>
  )
}

export function ParticleBackground() {
  return (
    <div style={{ position: 'fixed', inset: 0, zIndex: 0, pointerEvents: 'none' }}>
      <Canvas camera={{ position: [0, 0, 8], fov: 75 }}>
        <Particles count={800} />
      </Canvas>
    </div>
  )
}
