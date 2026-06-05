import { useNavigate, useLocation, Link } from 'react-router-dom'
import { useStore } from '../../store/useStore'
import { motion } from 'framer-motion'

export default function NavBar() {
  const { token, logout, wsConnected, alerts } = useStore()
  const navigate = useNavigate()
  const location = useLocation()
  const criticalCount = alerts.filter(a => a.severity === 'HIGH').length

  const links = [
    { to: '/dashboard', label: 'Command Center', icon: '⬡' },
    { to: '/insights',  label: 'AI Insights',    icon: '◈' },
  ]

  return (
    <nav style={{
      position: 'fixed', top: 0, left: 0, right: 0, zIndex: 1000,
      height: '64px',
      background: 'linear-gradient(90deg, rgba(0,8,20,0.95), rgba(0,18,51,0.95))',
      borderBottom: '1px solid rgba(0,180,216,0.2)',
      backdropFilter: 'blur(20px)',
      display: 'flex', alignItems: 'center',
      padding: '0 24px', gap: '24px'
    }}>
      {/* Logo */}
      <Link to="/" style={{ textDecoration: 'none', display: 'flex', alignItems: 'center', gap: '10px' }}>
        <div style={{
          width: '36px', height: '36px', borderRadius: '8px',
          background: 'linear-gradient(135deg, #00b4d8, #0096c7)',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: '18px', boxShadow: '0 0 20px rgba(0,180,216,0.5)'
        }}>⬡</div>
        <span style={{ fontSize: '18px', fontWeight: '700', letterSpacing: '-0.03em' }}>
          <span style={{ color: '#00b4d8' }}>Nova</span>
          <span style={{ color: '#caf0f8' }}>Twin</span>
        </span>
        <span style={{
          fontSize: '9px', fontFamily: 'JetBrains Mono, monospace',
          color: '#00f5a0', letterSpacing: '0.1em',
          padding: '2px 6px', border: '1px solid rgba(0,245,160,0.4)',
          borderRadius: '4px'
        }}>v4.0 LIVE</span>
      </Link>

      {/* Nav links */}
      <div style={{ display: 'flex', gap: '4px', flex: 1 }}>
        {links.map(link => (
          <Link key={link.to} to={link.to} style={{ textDecoration: 'none' }}>
            <div style={{
              padding: '8px 16px', borderRadius: '8px',
              background: location.pathname.startsWith(link.to) ? 'rgba(0,180,216,0.15)' : 'transparent',
              border: location.pathname.startsWith(link.to) ? '1px solid rgba(0,180,216,0.3)' : '1px solid transparent',
              color: location.pathname.startsWith(link.to) ? '#00b4d8' : '#90e0ef',
              fontSize: '14px', fontWeight: '500',
              display: 'flex', alignItems: 'center', gap: '6px',
              cursor: 'pointer', transition: 'all 0.2s'
            }}>
              <span>{link.icon}</span>{link.label}
            </div>
          </Link>
        ))}
      </div>

      {/* Status + alerts */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
        {/* WS status */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px' }}>
          <div className={`pulse-dot ${wsConnected ? '' : 'red'}`} style={{ width: '7px', height: '7px' }} />
          <span style={{ color: wsConnected ? '#00f5a0' : '#ff006e', fontFamily: 'monospace' }}>
            {wsConnected ? 'LIVE' : 'OFFLINE'}
          </span>
        </div>

        {/* Alerts */}
        {criticalCount > 0 && (
          <motion.div
            animate={{ scale: [1, 1.1, 1] }}
            transition={{ duration: 1, repeat: Infinity }}
            style={{
              padding: '4px 12px', borderRadius: '20px',
              background: 'rgba(255,0,110,0.15)',
              border: '1px solid rgba(255,0,110,0.5)',
              color: '#ff006e', fontSize: '12px', fontWeight: '700',
              fontFamily: 'monospace', cursor: 'pointer'
            }}
          >
            ⚠ {criticalCount} CRITICAL
          </motion.div>
        )}

        {/* Logout */}
        <button className="btn-holo" onClick={() => { logout(); navigate('/login') }}
          style={{ padding: '8px 16px', fontSize: '12px' }}>
          LOGOUT
        </button>
      </div>
    </nav>
  )
}
