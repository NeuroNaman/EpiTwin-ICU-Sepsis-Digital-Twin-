/**
 * CyberChart.jsx
 * ============
 * Futuristic, CSS-powered chart components for NovaTwin.
 * No dependencies beyond React — no radar charts, all custom SVG/CSS.
 */
import { useMemo } from 'react'
import { motion } from 'framer-motion'

/* ── Hexagon Bar ──────────────────────────────────────────────────── */
/**
 * HexBar: renders a vertical bar with a glowing gradient fill + value label.
 * Used in place of RadarChart / BarChart.
 */
export function HexBarChart({ data = [], height = 220, colorKey = 'color' }) {
  if (!data.length) return null
  const max = Math.max(...data.map(d => d.value || 0), 0.01)

  return (
    <div style={{ display: 'flex', alignItems: 'flex-end', gap: 8, height, padding: '0 4px' }}>
      {data.map((d, i) => {
        const pct = Math.min((d.value || 0) / max, 1)
        const barH = Math.max(pct * (height - 48), 4)
        const color = d[colorKey] || d.color || '#818cf8'
        return (
          <motion.div key={d.label || i} initial={{ scaleY: 0 }} animate={{ scaleY: 1 }}
            transition={{ delay: i * 0.06, duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
            style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4, transformOrigin: 'bottom' }}>
            {/* Value label */}
            <div style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color, fontWeight: 700,
              textShadow: `0 0 8px ${color}`, marginBottom: 2 }}>
              {typeof d.value === 'number' ? (d.value < 1 ? `${Math.round(d.value * 100)}%` : d.value.toFixed(1)) : d.value}
            </div>
            {/* Bar body */}
            <div style={{ width: '100%', height: barH, borderRadius: '4px 4px 2px 2px', position: 'relative', overflow: 'hidden',
              background: `linear-gradient(180deg, ${color} 0%, ${color}44 100%)`,
              boxShadow: `0 0 12px ${color}55, inset 0 0 8px ${color}22`,
              border: `1px solid ${color}40`,
            }}>
              {/* Scan line shimmer */}
              <div style={{ position: 'absolute', inset: 0,
                background: 'linear-gradient(180deg, rgba(255,255,255,0.12) 0%, transparent 40%)'
              }} />
            </div>
            {/* Label */}
            <div style={{ fontSize: '10px', color: 'var(--text-tertiary)', textAlign: 'center', fontWeight: 600,
              textTransform: 'uppercase', letterSpacing: '0.04em', lineHeight: 1.2 }}>
              {d.label}
            </div>
          </motion.div>
        )
      })}
    </div>
  )
}

/* ── Hexagon Spider (replaces RadarChart) ────────────────────────── */
export function SpiderChart({ data = [], size = 220 }) {
  const n = data.length
  if (n < 3) return null

  const cx = size / 2, cy = size / 2
  const r = (size / 2) * 0.72
  const angleStep = (Math.PI * 2) / n
  const getPoint = (i, ratio) => ({
    x: cx + Math.cos(angleStep * i - Math.PI / 2) * r * ratio,
    y: cy + Math.sin(angleStep * i - Math.PI / 2) * r * ratio,
  })

  const levels = [0.25, 0.5, 0.75, 1.0]
  const color = '#00d4ff'

  // Build polygon path from data values (0-1 normalized)
  const max = Math.max(...data.map(d => d.value || 0), 0.01)
  const polyPts = data.map((d, i) => getPoint(i, Math.min((d.value || 0) / max, 1)))
  const polyPath = polyPts.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ') + ' Z'

  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} style={{ overflow: 'visible' }}>
      <defs>
        <radialGradient id="spider-fill" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor={color} stopOpacity={0.35} />
          <stop offset="100%" stopColor={color} stopOpacity={0.05} />
        </radialGradient>
        <filter id="spider-glow">
          <feGaussianBlur stdDeviation="2" result="blur" />
          <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
        </filter>
      </defs>

      {/* Grid rings */}
      {levels.map(lvl => {
        const pts = data.map((_, i) => getPoint(i, lvl))
        const path = pts.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ') + ' Z'
        return <path key={lvl} d={path} fill="none" stroke="rgba(0,212,255,0.12)" strokeWidth={1} />
      })}

      {/* Axis spokes */}
      {data.map((_, i) => {
        const end = getPoint(i, 1)
        return <line key={i} x1={cx} y1={cy} x2={end.x} y2={end.y} stroke="rgba(0,212,255,0.1)" strokeWidth={1} />
      })}

      {/* Data polygon */}
      <motion.path initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.8 }}
        d={polyPath} fill="url(#spider-fill)" stroke={color} strokeWidth={2}
        filter="url(#spider-glow)" />

      {/* Data points + labels */}
      {polyPts.map((p, i) => (
        <g key={i}>
          <circle cx={p.x} cy={p.y} r={3.5} fill={color}
            style={{ filter: `drop-shadow(0 0 4px ${color})` }} />
        </g>
      ))}

      {/* Labels on outer ring */}
      {data.map((d, i) => {
        const labelR = r * 1.22
        const lp = { x: cx + Math.cos(angleStep * i - Math.PI / 2) * labelR,
                      y: cy + Math.sin(angleStep * i - Math.PI / 2) * labelR }
        return (
          <text key={i} x={lp.x} y={lp.y} textAnchor="middle" dominantBaseline="middle"
            fill="var(--text-secondary)" fontSize="9" fontWeight="600"
            fontFamily="var(--font-mono)" textTransform="uppercase">
            {d.label}
          </text>
        )
      })}
    </svg>
  )
}

/* ── Donut / Ring chart ───────────────────────────────────────────── */
export function RingChart({ value = 0, max = 100, color = '#00d4ff', label = '', size = 120, thickness = 10 }) {
  const r = (size - thickness) / 2
  const circ = 2 * Math.PI * r
  const pct = Math.min(value / max, 1)
  const dash = pct * circ

  return (
    <div style={{ position: 'relative', width: size, height: size, flexShrink: 0 }}>
      <svg width={size} height={size} style={{ transform: 'rotate(-90deg)' }}>
        <defs>
          <filter id={`ring-glow-${label}`}>
            <feGaussianBlur stdDeviation="3" result="blur" />
            <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
          </filter>
        </defs>
        {/* Track */}
        <circle cx={size/2} cy={size/2} r={r} fill="none"
          stroke="rgba(0,212,255,0.08)" strokeWidth={thickness} strokeLinecap="round" />
        {/* Value arc */}
        <motion.circle cx={size/2} cy={size/2} r={r} fill="none"
          stroke={color} strokeWidth={thickness} strokeLinecap="round"
          strokeDasharray={circ}
          initial={{ strokeDashoffset: circ }}
          animate={{ strokeDashoffset: circ - dash }}
          transition={{ duration: 1.2, ease: [0.22, 1, 0.36, 1] }}
          style={{ filter: `drop-shadow(0 0 6px ${color})` }} />
      </svg>
      <div style={{ position: 'absolute', inset: 0, display: 'flex',
        flexDirection: 'column', alignItems: 'center', justifyContent: 'center' }}>
        <div style={{ fontSize: size < 100 ? '13px' : '16px', fontWeight: 800, color,
          fontFamily: 'var(--font-mono)', textShadow: `0 0 12px ${color}` }}>
          {Math.round(pct * 100)}%
        </div>
        {label && <div style={{ fontSize: '9px', color: 'var(--text-tertiary)', textTransform: 'uppercase',
          letterSpacing: '0.06em', marginTop: 2, fontWeight: 600 }}>{label}</div>}
      </div>
    </div>
  )
}

/* ── Waveform / Area bars ─────────────────────────────────────────── */
export function WaveformChart({ data = [], color = '#00d4ff', height = 60 }) {
  const max = Math.max(...data.map(d => d.v || d.value || 0), 1)
  const n = data.length
  return (
    <div style={{ display: 'flex', alignItems: 'flex-end', gap: 2, height, overflow: 'hidden' }}>
      {data.map((d, i) => {
        const v = d.v ?? d.value ?? 0
        const pct = Math.max(v / max, 0.04)
        return (
          <div key={i} style={{
            flex: 1, height: `${pct * 100}%`, minHeight: 2,
            background: `linear-gradient(180deg, ${color} 0%, ${color}44 100%)`,
            borderRadius: '2px 2px 0 0',
            opacity: 0.5 + pct * 0.5,
            boxShadow: `0 0 4px ${color}66`,
          }} />
        )
      })}
    </div>
  )
}

/* ── Cylinder 3D Bar (single metric) ─────────────────────────────── */
export function CylinderBar({ value = 0, max = 100, label = '', color = '#818cf8', unit = '' }) {
  const pct = Math.min(value / max, 1)
  const h = Math.max(pct * 120, 4)
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4 }}>
      {/* Value */}
      <div style={{ fontSize: '12px', fontWeight: 700, fontFamily: 'var(--font-mono)', color,
        textShadow: `0 0 8px ${color}` }}>
        {value}{unit}
      </div>
      {/* Cylinder shell */}
      <div style={{ width: 28, height: 128, background: 'rgba(0,212,255,0.06)',
        borderRadius: 14, border: '1px solid rgba(0,212,255,0.1)', position: 'relative', overflow: 'hidden' }}>
        {/* Fill */}
        <motion.div initial={{ height: 0 }} animate={{ height: h }}
          transition={{ duration: 1, ease: [0.22, 1, 0.36, 1] }}
          style={{ position: 'absolute', bottom: 0, left: 0, right: 0,
            background: `linear-gradient(180deg, ${color} 0%, ${color}66 100%)`,
            boxShadow: `0 0 12px ${color}44`,
            borderRadius: '0 0 14px 14px',
          }} />
        {/* Top shine */}
        <div style={{ position: 'absolute', top: 0, left: 0, right: 0, height: 12,
          background: 'linear-gradient(180deg, rgba(255,255,255,0.12), transparent)',
          borderRadius: '14px 14px 0 0' }} />
      </div>
      <div style={{ fontSize: '10px', color: 'var(--text-tertiary)', textTransform: 'uppercase',
        letterSpacing: '0.05em', fontWeight: 600 }}>{label}</div>
    </div>
  )
}
