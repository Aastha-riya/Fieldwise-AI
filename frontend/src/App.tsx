import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Dashboard from './pages/Dashboard'
import TaskWorkspace from './pages/TaskWorkspace'
import EvidenceCentre from './pages/EvidenceCentre'
import AICopilot from './pages/AICopilot'
import ValidationCentre from './pages/ValidationCentre'
import ReportCentre from './pages/ReportCentre'

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/"           element={<Dashboard />} />
        <Route path="/tasks"      element={<Dashboard />} />
        <Route path="/tasks/:id"  element={<TaskWorkspace />} />
        <Route path="/evidence"   element={<EvidenceCentre />} />
        <Route path="/copilot"    element={<AICopilot />} />
        <Route path="/validation" element={<ValidationCentre />} />
        <Route path="/report"     element={<ReportCentre />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
