import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { useStore } from './store/useStore'
import Sidebar from './components/ui/Sidebar'
import Landing from './pages/Landing'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import PatientTwin from './pages/PatientTwin'
import Counterfactual from './pages/Counterfactual'
import Phenotype from './pages/Phenotype'
import Insights from './pages/Insights'
import GenAIChat from './pages/GenAIChat'
import ClinicalAgent from './pages/ClinicalAgent'
import SecondOpinion from './pages/SecondOpinion'
import Compare from './pages/Compare'
import ICUOverview from './pages/ICUOverview'
import StreamMonitor from './pages/StreamMonitor'
import './index.css'

function AppLayout({ children }) {
  return (
    <div className="app-layout">
      <Sidebar />
      <main className="app-main">{children}</main>
    </div>
  )
}

function ProtectedRoute({ children }) {
  const token = useStore(s => s.token)
  if (!token) return <Navigate to="/login" replace />
  return <AppLayout>{children}</AppLayout>
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
        <Route path="/patient/:id" element={<ProtectedRoute><PatientTwin /></ProtectedRoute>} />
        <Route path="/counterfactual/:id?" element={<ProtectedRoute><Counterfactual /></ProtectedRoute>} />
        <Route path="/phenotype/:id?" element={<ProtectedRoute><Phenotype /></ProtectedRoute>} />
        <Route path="/insights" element={<ProtectedRoute><Insights /></ProtectedRoute>} />
        <Route path="/genai" element={<ProtectedRoute><GenAIChat /></ProtectedRoute>} />
        <Route path="/agent" element={<ProtectedRoute><ClinicalAgent /></ProtectedRoute>} />
        <Route path="/second-opinion" element={<ProtectedRoute><SecondOpinion /></ProtectedRoute>} />
        <Route path="/compare" element={<ProtectedRoute><Compare /></ProtectedRoute>} />
        <Route path="/icu-overview" element={<ProtectedRoute><ICUOverview /></ProtectedRoute>} />
        <Route path="/stream-monitor" element={<ProtectedRoute><StreamMonitor /></ProtectedRoute>} />
      </Routes>
    </BrowserRouter>
  )
}
