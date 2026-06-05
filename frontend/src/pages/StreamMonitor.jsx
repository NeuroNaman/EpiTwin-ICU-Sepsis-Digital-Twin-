import { useState, useEffect, useRef } from 'react'
import { motion } from 'framer-motion'
import { useStore, API_BASE } from '../store/useStore'

export default function StreamMonitor() {
  const { token } = useStore()
  const [status, setStatus] = useState(null)
  const [streamingPts, setStreamingPts] = useState([])
  const [selectedPt, setSelectedPt] = useState('')
  const [feed, setFeed] = useState([])
  const [wsActive, setWsActive] = useState(false)
  const wsRef = useRef(null)
  const feedRef = useRef(null)

  const hdrs = { Authorization: `Bearer ${token}` }

  const refresh = () => {
    fetch(`${API_BASE}/stream/status`, { headers: hdrs }).then(r => r.json()).then(setStatus).catch(() => {})
    fetch(`${API_BASE}/stream/patients`, { headers: hdrs }).then(r => r.json()).then(d => setStreamingPts(d.streaming || [])).catch(() => {})
  }

  useEffect(() => { if (token) refresh() }, [token])

  // Auto-scroll feed
  useEffect(() => {
    if (feedRef.current) feedRef.current.scrollTop = feedRef.current.scrollHeight
  }, [feed])

  const connectWS = () => {
    if (!selectedPt || !token) return
    if (wsRef.current) wsRef.current.close()

    setFeed([])
    const ws = new WebSocket(`ws://localhost:8000/ws/patient/${selectedPt}/stream?token=${token}&interval=3`)
    wsRef.current = ws
    setWsActive(true)

    ws.onmessage = (e) => {
      try {
        const d = JSON.parse(e.data)
        setFeed(prev => [...prev.slice(-80), { ...d, _ts: new Date().toLocaleTimeString() }])
        if (d.type === 'vital_update') refresh()
      } catch {}
    }
    ws.onclose = () => { setWsActive(false); refresh() }
    ws.onerror = () => setWsActive(false)
  }

  const disconnectWS = () => {
    wsRef.current?.close()
    setWsActive(false)
  }

  const riskColor = (r) => r > 0.6 ? 'var(--rose)' : r > 0.3 ? 'var(--amber)' : 'var(--emerald)'
  const eventColor = (type) => type === 'alert' ? 'var(--rose)' : type === 'connected' ? 'var(--emerald)' : type === 'error' ? 'var(--rose)' : 'var(--indigo)'

  return (
    <div className="page">
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: 24 }}>
        <div>
          <h1 className="page-title">◉ Live Stream Monitor</h1>
          <p className="page-subtitle">Real-time WebSocket vital streaming — connect to any patient</p>
        </div>
        <button className="btn btn-secondary btn-sm" onClick={refresh}>↺ Refresh</button>
      </div>

      {/* Status cards */}
      <div className="grid-3" style={{ marginBottom: 24 }}>
        {[
          { label: 'Active Connections', value: status?.total_connections ?? '—', color: 'var(--indigo)' },
          { label: 'Patients Streaming', value: status?.active_patients?.length ?? 0, color: 'var(--emerald)' },
          { label: 'Stream Interval', value: status ? `${status.stream_interval_s}s` : '—', color: 'var(--amber)' },
        ].map(s => (
          <div key={s.label} className="stat-card" style={{ borderLeft: `3px solid ${s.color}` }}>
            <div className="stat-label">{s.label}</div>
            <div className="stat-value" style={{ color: s.color, fontFamily: 'var(--font-mono)' }}>{s.value}</div>
          </div>
        ))}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '280px 1fr', gap: 20 }}>
        {/* Left panel */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {/* Connect */}
          <div className="card" style={{ padding: 20 }}>
            <h3 style={{ fontSize: '14px', marginBottom: 14 }}>Connect to Patient</h3>
            <label className="input-label">Patient ID</label>
            <input className="input" value={selectedPt} onChange={e => setSelectedPt(e.target.value)}
              placeholder="e.g. 1, 2, 3…" style={{ marginBottom: 12 }} />
            {!wsActive ? (
              <button className="btn btn-primary" style={{ width: '100%', justifyContent: 'center' }}
                onClick={connectWS} disabled={!selectedPt}>
                ▶ Connect Stream
              </button>
            ) : (
              <button className="btn btn-danger" style={{ width: '100%', justifyContent: 'center' }}
                onClick={disconnectWS}>
                ■ Disconnect
              </button>
            )}
            {wsActive && (
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 10, fontSize: '12px', color: 'var(--emerald)' }}>
                <motion.div animate={{ opacity: [1, 0.3, 1] }} transition={{ duration: 1.2, repeat: Infinity }}
                  style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--emerald)' }} />
                Streaming patient {selectedPt}
              </div>
            )}
          </div>

          {/* Active streams */}
          <div className="card" style={{ padding: 20 }}>
            <h3 style={{ fontSize: '14px', marginBottom: 12 }}>Actively Streamed Patients</h3>
            {streamingPts.length === 0 ? (
              <p style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>No active streams</p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                {streamingPts.map(pid => (
                  <div key={pid} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '6px 10px',
                    background: 'var(--bg-overlay)', borderRadius: 'var(--r-sm)' }}>
                    <div className="status-dot stable" />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '13px' }}>Patient {pid}</span>
                    <button className="btn btn-ghost btn-sm" style={{ marginLeft: 'auto', padding: '2px 8px' }}
                      onClick={() => { setSelectedPt(String(pid)); }}>
                      Select
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Protocol reference */}
          <div className="card" style={{ padding: 20 }}>
            <h3 style={{ fontSize: '13px', marginBottom: 10 }}>WS Event Types</h3>
            {[
              { type: 'connected', desc: 'Initial handshake' },
              { type: 'vital_update', desc: 'New vitals + risk score' },
              { type: 'alert', desc: 'HIGH severity anomaly' },
              { type: 'error', desc: 'Auth failure / not found' },
            ].map(ev => (
              <div key={ev.type} style={{ display: 'flex', gap: 8, marginBottom: 6, fontSize: '12px' }}>
                <span style={{ fontFamily: 'var(--font-mono)', color: eventColor(ev.type), fontWeight: 600, minWidth: 90 }}>
                  {ev.type}
                </span>
                <span style={{ color: 'var(--text-secondary)' }}>{ev.desc}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Live feed */}
        <div className="card" style={{ padding: 0, display: 'flex', flexDirection: 'column', maxHeight: 680 }}>
          <div className="card-header">
            <span style={{ fontSize: '13px', fontWeight: 600 }}>
              Live Event Feed {wsActive && <span style={{ color: 'var(--emerald)' }}>● LIVE</span>}
            </span>
            <button className="btn btn-ghost btn-sm" onClick={() => setFeed([])}>Clear</button>
          </div>

          {feed.length === 0 ? (
            <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center',
              color: 'var(--text-tertiary)', fontSize: '14px', flexDirection: 'column', gap: 12 }}>
              <div style={{ fontSize: 32, opacity: 0.15 }}>◉</div>
              {wsActive ? 'Waiting for first event…' : 'Connect to a patient to see live events'}
            </div>
          ) : (
            <div ref={feedRef} style={{ flex: 1, overflowY: 'auto', padding: 16, display: 'flex', flexDirection: 'column', gap: 6 }}>
              {feed.map((ev, i) => (
                <motion.div key={i} initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }}
                  style={{ padding: '8px 14px', borderRadius: 'var(--r-md)', background: 'var(--bg-overlay)',
                    borderLeft: `3px solid ${eventColor(ev.type)}`, fontSize: '12px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                    <span style={{ fontFamily: 'var(--font-mono)', color: eventColor(ev.type), fontWeight: 600 }}>
                      {ev.type?.toUpperCase()}
                    </span>
                    <span style={{ color: 'var(--text-tertiary)', fontSize: '11px' }}>{ev._ts}</span>
                  </div>

                  {ev.type === 'vital_update' && (
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 6 }}>
                      {[
                        ['BP', ev.vitals?.blood_pressure, 'mmHg'],
                        ['HR', ev.vitals?.heart_rate, 'bpm'],
                        ['Glucose', ev.vitals?.glucose, 'mg/dL'],
                        ['Risk', ev.risk != null ? `${Math.round(ev.risk * 100)}%` : null, ''],
                      ].map(([l, v, u]) => v != null && (
                        <div key={l} style={{ padding: '4px 8px', background: 'var(--bg-base)', borderRadius: 6 }}>
                          <div style={{ fontSize: '10px', color: 'var(--text-tertiary)' }}>{l}</div>
                          <div style={{ fontFamily: 'var(--font-mono)', fontWeight: 600,
                            color: l === 'Risk' ? riskColor(ev.risk) : 'var(--text-primary)' }}>
                            {v}{u && <span style={{ fontSize: '9px', color: 'var(--text-tertiary)', marginLeft: 2 }}>{u}</span>}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  {ev.type === 'alert' && (
                    <div style={{ color: 'var(--rose)', fontWeight: 500 }}>{ev.message}</div>
                  )}

                  {ev.type === 'connected' && (
                    <div style={{ color: 'var(--emerald)' }}>{ev.message}</div>
                  )}

                  {ev.type === 'error' && (
                    <div style={{ color: 'var(--rose)' }}>{ev.message}</div>
                  )}
                </motion.div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
