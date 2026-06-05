import { useNavigate } from 'react-router-dom'

const NAV_LINKS = [
  { group: 'Platform', links: ['Command Center', 'Digital Twin', 'AI Insights', 'Compare Patients'] },
  { group: 'Intelligence', links: ['Medical AI Chat', 'Clinical Agent', 'Second Opinion', 'Subphenotyping'] },
  { group: 'Research', links: ['PhysioNet Data', 'Model Cards', 'API Documentation', 'Explainability'] },
  { group: 'Company', links: ['About NovaTwin', 'Clinical Validation', 'Privacy Policy', 'Contact'] },
]

export default function LandingFooter() {
  const navigate = useNavigate()

  return (
    <footer style={{
      background: '#00010a', borderTop: '1px solid rgba(255,255,255,0.07)',
      padding: '64px 6vw 32px',
    }}>
      <div style={{ maxWidth: 1200, margin: '0 auto' }}>

        {/* Top row */}
        <div style={{ display: 'grid', gridTemplateColumns: '2fr repeat(4, 1fr)', gap: 40, marginBottom: 56 }}>
          {/* Brand */}
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
              <div style={{
                width: 36, height: 36, borderRadius: 9,
                background: 'linear-gradient(135deg, #00d4ff, #0060ff)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                fontWeight: 900, fontSize: 16, color: '#000',
              }}>N</div>
              <span style={{ fontSize: 16, fontWeight: 700, color: '#fff' }}>NovaTwin</span>
            </div>
            <p style={{ fontSize: 13, color: 'rgba(255,255,255,0.35)', lineHeight: 1.7, marginBottom: 20, maxWidth: 240 }}>
              The world's first AI-powered ICU digital twin. Predict sepsis 6 hours early. Built on real PhysioNet data.
            </p>
            <div style={{ display: 'flex', gap: 8 }}>
              {['AUC 0.92', 'PhysioNet', 'Groq AI'].map(tag => (
                <span key={tag} style={{ fontSize: 10, padding: '3px 8px', borderRadius: 4, background: 'rgba(0,212,255,0.08)', border: '1px solid rgba(0,212,255,0.2)', color: 'rgba(0,212,255,0.7)', fontFamily: 'monospace', letterSpacing: '0.05em' }}>
                  {tag}
                </span>
              ))}
            </div>
          </div>

          {/* Nav groups */}
          {NAV_LINKS.map(group => (
            <div key={group.group}>
              <div style={{ fontSize: 11, fontWeight: 700, color: 'rgba(255,255,255,0.3)', textTransform: 'uppercase', letterSpacing: '0.1em', marginBottom: 14 }}>
                {group.group}
              </div>
              {group.links.map(link => (
                <div key={link} onClick={() => link === 'Command Center' && navigate('/login')}
                  style={{ fontSize: 13, color: 'rgba(255,255,255,0.45)', marginBottom: 10, cursor: 'pointer', transition: 'color 0.15s' }}
                  onMouseEnter={e => e.target.style.color = '#00d4ff'}
                  onMouseLeave={e => e.target.style.color = 'rgba(255,255,255,0.45)'}
                >
                  {link}
                </div>
              ))}
            </div>
          ))}
        </div>

        {/* System status bar */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 24, padding: '16px 0', borderTop: '1px solid rgba(255,255,255,0.06)', borderBottom: '1px solid rgba(255,255,255,0.06)', marginBottom: 24 }}>
          {[
            { label: 'API', status: 'Operational' },
            { label: 'ML Engine', status: 'Operational' },
            { label: 'WebSocket', status: 'Operational' },
            { label: 'GenAI', status: 'Operational' },
          ].map(s => (
            <div key={s.label} style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <div style={{ width: 6, height: 6, borderRadius: '50%', background: '#34d399' }} />
              <span style={{ fontSize: 11, color: 'rgba(255,255,255,0.35)', fontFamily: 'monospace' }}>{s.label}: {s.status}</span>
            </div>
          ))}
          <div style={{ marginLeft: 'auto', fontSize: 11, color: 'rgba(255,255,255,0.25)', fontFamily: 'monospace' }}>
            v4.0.0 · FastAPI + React + Three.js
          </div>
        </div>

        {/* Bottom */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
          <div style={{ fontSize: 12, color: 'rgba(255,255,255,0.2)' }}>
            © 2025 NovaTwin. Built on real PhysioNet MIMIC ICU data. For research and demonstration purposes.
          </div>
          <div style={{ fontSize: 12, color: 'rgba(255,255,255,0.2)', fontFamily: 'monospace' }}>
            Trained on 70,785 real ICU patient records · Not for clinical use without validation
          </div>
        </div>
      </div>
    </footer>
  )
}
