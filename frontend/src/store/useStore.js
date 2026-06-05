import { create } from 'zustand'

const API = 'http://localhost:8000'

export const useStore = create((set, get) => ({
  // Auth
  token: localStorage.getItem('novatwin_token') || null,
  user: null,

  login: async (username, password) => {
    const form = new URLSearchParams({ username, password })
    const res = await fetch(`${API}/auth/login`, { method: 'POST', body: form })
    if (!res.ok) throw new Error('Invalid credentials')
    const data = await res.json()
    localStorage.setItem('novatwin_token', data.access_token)
    set({ token: data.access_token, user: username })
    return data
  },

  logout: () => {
    localStorage.removeItem('novatwin_token')
    set({ token: null, user: null, patients: [], alerts: [] })
  },

  // Patients
  patients: [],
  selectedPatient: null,
  setSelectedPatient: (p) => set({ selectedPatient: p }),

  fetchPatients: async () => {
    const { token } = get()
    try {
      const res = await fetch(`${API}/patient/list`, {
        headers: { Authorization: `Bearer ${token}` }
      })
      if (!res.ok) return
      const data = await res.json()
      set({ patients: data.patients || [] })
    } catch {}
  },

  // Live vitals (WebSocket)
  liveVitals: {},
  setLiveVitals: (pid, vitals) => set(s => ({
    liveVitals: { ...s.liveVitals, [pid]: vitals }
  })),

  // Alerts
  alerts: [],
  addAlert: (alert) => set(s => ({
    alerts: [{ ...alert, id: Date.now(), ts: new Date() }, ...s.alerts].slice(0, 50)
  })),
  clearAlerts: () => set({ alerts: [] }),

  // WebSocket
  wsConnected: false,
  setWsConnected: (v) => set({ wsConnected: v }),

  // TFT / Counterfactual / Phenotype cache
  tftResults: {},
  setTftResult: (pid, data) => set(s => ({ tftResults: { ...s.tftResults, [pid]: data } })),

  cfResults: {},
  setCfResult: (pid, data) => set(s => ({ cfResults: { ...s.cfResults, [pid]: data } })),

  phenoResults: {},
  setPhenoResult: (pid, data) => set(s => ({ phenoResults: { ...s.phenoResults, [pid]: data } })),
}))

export const API_BASE = API
