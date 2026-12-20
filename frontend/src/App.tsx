import { useEffect, useState } from "react";
import { BookOpen, Search, Settings, ShieldCheck } from "lucide-react";

type ApiStatus = {
  name: string;
  version: string;
  phase: string;
};

export default function App() {
  const [apiStatus, setApiStatus] = useState<ApiStatus | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/status")
      .then((response) => {
        if (!response.ok) throw new Error(`API returned ${response.status}`);
        return response.json() as Promise<ApiStatus>;
      })
      .then(setApiStatus)
      .catch((error: Error) => setApiError(error.message));
  }, []);

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><BookOpen size={21} /></div>
          <span>ComicSmith</span>
        </div>
        <nav aria-label="Main navigation">
          <a className="nav-item active" href="#"><BookOpen size={18} /> Workspace</a>
          <a className="nav-item disabled" href="#" aria-disabled="true"><Search size={18} /> Identify comics</a>
          <a className="nav-item disabled" href="#" aria-disabled="true"><Settings size={18} /> Settings</a>
        </nav>
        <div className="sidebar-footer">Independent comic library tools</div>
      </aside>

      <section className="content">
        <header className="topbar">
          <div>
            <p className="eyebrow">YOUR COMIC WORKSPACE</p>
            <h1>Welcome to ComicSmith</h1>
          </div>
          <div className="connection">
            <span className={apiStatus ? "status-dot online" : "status-dot"} />
            {apiStatus ? "API connected" : apiError ? "API unavailable" : "Connecting"}
          </div>
        </header>

        <section className="welcome-card">
          <div className="welcome-icon"><ShieldCheck size={24} /></div>
          <div>
            <p className="eyebrow">FOUNDATION IN PLACE</p>
            <h2>A better way to organize your comics.</h2>
            <p className="muted">ComicSmith is being built around accurate identification, transparent matching, and safe metadata updates.</p>
          </div>
        </section>

        <div className="section-heading">
          <div>
            <p className="eyebrow">DEVELOPMENT</p>
            <h2>Workspace status</h2>
          </div>
        </div>

        <div className="status-grid">
          <article className="status-card">
            <span className="card-label">Application</span>
            <strong>{apiStatus?.name ?? "ComicSmith"}</strong>
            <span className="card-note">{apiStatus ? `Version ${apiStatus.version}` : "Waiting for backend"}</span>
          </article>
          <article className="status-card">
            <span className="card-label">Backend</span>
            <strong>{apiStatus ? "Online" : apiError ? "Unavailable" : "Checking"}</strong>
            <span className="card-note">{apiError ?? "FastAPI service connection"}</span>
          </article>
          <article className="status-card">
            <span className="card-label">Current milestone</span>
            <strong>Phase 1</strong>
            <span className="card-note">Application skeleton</span>
          </article>
        </div>

        <p className="footer-note">Library scanning, comic identification, and tagging workflows will be added in upcoming milestones.</p>
      </section>
    </main>
  );
}
