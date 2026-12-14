import { Navigate, Route, Routes } from "react-router-dom";
import JobsPage from "./pages/JobsPage";
import NewJobPage from "./pages/NewJobPage";
import PeoplePage from "./pages/PeoplePage";

export default function App() {
  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="app-header-inner">
          <div className="brand">
            <span className="brand-mark">TF</span>
            <div>
              <h1 className="brand-title">Talent Finder</h1>
              <p className="brand-subtitle">JD-driven candidate discovery &amp; shortlisting</p>
            </div>
          </div>
        </div>
      </header>

      <main className="app-main">
        <Routes>
          <Route path="/" element={<Navigate to="/jobs" replace />} />
          <Route path="/jobs" element={<JobsPage />} />
          <Route path="/jobs/new" element={<NewJobPage />} />
          <Route path="/jobs/:id/people" element={<PeoplePage />} />
          <Route path="*" element={<Navigate to="/jobs" replace />} />
        </Routes>
      </main>
    </div>
  );
}
