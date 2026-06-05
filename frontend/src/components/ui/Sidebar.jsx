import { NavLink, useNavigate } from 'react-router-dom'
import { useStore } from '../../store/useStore'
import { motion, AnimatePresence } from 'framer-motion'

const NAV = [
  {
    section: 'Monitor',
    items: [
      { to: '/dashboard',      icon: '⬡', label: 'Command Center' },
      { to: '/compare',        icon: '⊞', label: 'Compare Patients' },
      { to: '/icu-overview',   icon: '◈', label: 'ICU Overview' },
      { to: '/stream-monitor', icon: '◉', label: 'Live Streams' },
    ]
  },
  {
    section: 'Analysis',
    items: [
      { to: '/insights',       icon: '◈', label: 'AI Insights' },
      { to: '/counterfactual', icon: '⟳', label: 'What-If Simulator' },
      { to: '/phenotype',      icon: '⬡', label: 'Subphenotyping' },
    ]
  },
  {
    section: 'Intelligence',
    items: [
      { to: '/genai',          icon: '✦', label: 'Medical AI Chat' },
      { to: '/agent',          icon: '◉', label: 'Clinical Agent' },
      { to: '/second-opinion', icon: '⊕', label: 'Second Opinion' },
    ]
  },
]

export default function Sidebar() {
  const { logout, wsConnected, alerts, user } = useStore()
  const navigate = useNavigate()
  const criticals = alerts.filter(a => a.severity === 'HIGH').length

  return (
    <aside className="app-sidebar">
      {/* Logo */}
      <div className="sidebar-logo">
        <div className="sidebar-logo-mark">N</div>
        <div>
          <div style={{ fontSize: '14px', fontWeight: '700', color: 'var(--text-primary)', lineHeight: 1 }}>
            NovaTwin
          </div>
          <div style={{ fontSize: '10px', color: 'var(--text-tertiary)', marginTop: '2px' }}>ICU Intelligence</div>
        </div>
      </div>

      {/* Navigation */}
      <nav className="sidebar-nav">
        {NAV.map(section => (
          <div key={section.section}>
            <div className="nav-section-label">{section.section}</div>
            {section.items.map(item => (
              <NavLink key={item.to} to={item.to} style={{ textDecoration: 'none' }}>
                {({ isActive }) => (
                  <div className={`nav-item ${isActive ? 'active' : ''}`}>
                    <span className="nav-icon">{item.icon}</span>
                    <span>{item.label}</span>
                    {item.to === '/dashboard' && criticals > 0 && (
                      <motion.span animate={{ scale: [1, 1.2, 1] }} transition={{ duration: 1.5, repeat: Infinity }}
                        style={{ marginLeft: 'auto', background: 'var(--rose-dim)', color: 'var(--rose)',
                          border: '1px solid rgba(251,113,133,0.25)', borderRadius: '10px',
                          padding: '1px 7px', fontSize: '10px', fontWeight: '700' }}>
                        {criticals}
                      </motion.span>
                    )}
                  </div>
                )}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>

      {/* Footer */}
      <div className="sidebar-footer">
        {/* WS status */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '8px 10px',
          background: 'var(--bg-overlay)', borderRadius: 'var(--r-md)', marginBottom: '8px' }}>
          <div className={`status-dot ${wsConnected ? 'stable' : 'offline'}`} />
          <span style={{ fontSize: '12px', color: wsConnected ? 'var(--emerald)' : 'var(--text-tertiary)' }}>
            {wsConnected ? 'Live Stream' : 'Offline'}
          </span>
          <span style={{ marginLeft: 'auto', fontSize: '10px', fontFamily: 'var(--font-mono)',
            color: 'var(--text-tertiary)' }}>AUC 0.92</span>
        </div>

        {/* User */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', padding: '8px 10px' }}>
          <div style={{ width: '28px', height: '28px', borderRadius: '50%',
            background: 'var(--indigo-dim)', border: '1px solid rgba(129,140,248,0.3)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontSize: '12px', color: 'var(--indigo)', fontWeight: '700', flexShrink: 0 }}>
            {(user || 'A').charAt(0).toUpperCase()}
          </div>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ fontSize: '13px', fontWeight: '500', color: 'var(--text-primary)', truncate: true }}>{user || 'Admin'}</div>
            <div style={{ fontSize: '11px', color: 'var(--text-tertiary)' }}>Clinician</div>
          </div>
          <button className="btn btn-ghost btn-sm" onClick={() => { logout(); navigate('/login') }}
            title="Logout" style={{ padding: '4px 8px', fontSize: '13px' }}>↩</button>
        </div>
      </div>
    </aside>
  )
}
