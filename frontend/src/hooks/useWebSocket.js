import { useEffect, useRef } from 'react'
import { useStore } from '../store/useStore'

const WS_BASE = 'ws://localhost:8000'

export function useWebSocket(patientId) {
  const token = useStore(s => s.token)
  const setLiveVitals = useStore(s => s.setLiveVitals)
  const addAlert = useStore(s => s.addAlert)
  const setWsConnected = useStore(s => s.setWsConnected)
  const wsRef = useRef(null)

  useEffect(() => {
    if (!token || !patientId) return

    // Correct WS URL: /ws/patient/{id}/stream?token=...
    const ws = new WebSocket(`${WS_BASE}/ws/patient/${patientId}/stream?token=${token}`)
    wsRef.current = ws

    ws.onopen = () => setWsConnected(true)
    ws.onclose = () => setWsConnected(false)
    ws.onerror = () => setWsConnected(false)

    ws.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data)
        if (msg.type === 'vital_update') {
          // Backend sends vitals as msg.vitals, risk as msg.risk
          setLiveVitals(patientId, {
            hr: msg.vitals?.heart_rate ?? msg.data?.hr,
            bp: msg.vitals?.blood_pressure ?? msg.data?.bp,
            glucose: msg.vitals?.glucose ?? msg.data?.glucose,
            inflammation: msg.vitals?.inflammation ?? msg.data?.inflammation,
            risk: msg.risk,
          })
        } else if (msg.type === 'alert') {
          addAlert({ ...msg, patient_id: patientId, severity: msg.severity })
        }
      } catch {}
    }

    return () => { ws.close(); setWsConnected(false) }
  }, [token, patientId])

  return wsRef
}
