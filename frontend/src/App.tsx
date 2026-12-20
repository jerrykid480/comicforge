import { useEffect, useState } from "react";
import { BookOpen, CheckCircle2, FileArchive, Search, Settings, ShieldCheck, UploadCloud } from "lucide-react";

type ApiStatus = { name: string; version: string; phase: string };
type ComicInspection = {
  filename: string;
  archive_type: string;
  valid: boolean;
  entry_count: number;
  page_count: number;
  cover_entry: string | null;
  pages: string[];
  file_size_bytes: number;
  metadata_source: string | null;
  metadata: Record<string, string | null> | null;
};

export default function App() {
  const [apiStatus, setApiStatus] = useState<ApiStatus | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [inspection, setInspection] = useState<ComicInspection | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    fetch("/api/status")
      .then((response) => {
        if (!response.ok) throw new Error("API returned " + response.status);
        return response.json() as Promise<ApiStatus>;
      })
      .then(setApiStatus)
      .catch((error: Error) => setApiError(error.message));
  }, []);

  async function inspectComic(file?: File) {
    if (!file) return;
    setUploading(true);
    setUploadError(null);
    setInspection(null);
    const form = new FormData();
    form.append("file", file);
    try {
      const response = await fetch("/api/comics/inspect", { method: "POST", body: form });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Upload failed (" + response.status + ")");
      setInspection(payload as ComicInspection);
    } catch (error) {
      setUploadError(error instanceof Error ? error.message : "Unable to inspect this comic.");
    } finally {
      setUploading(false);
    }
  }

  const metadataRows = inspection?.metadata
    ? Object.entries(inspection.metadata).filter(([, value]) => value)
    : [];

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
            <p className="eyebrow">READ-ONLY INSPECTION</p>
            <h2>Start by opening a comic.</h2>
            <p className="muted">ComicSmith can inspect CBZ and CBR archives, list their pages, and read existing ComicInfo.xml metadata. Your uploaded file is inspected temporarily and is not modified or retained.</p>
          </div>
        </section>

        <section className="upload-panel">
          <div className="upload-heading">
            <div className="upload-icon"><UploadCloud size={21} /></div>
            <div>
              <h2>Inspect a comic archive</h2>
              <p className="muted">CBZ and CBR formats supported, maximum upload size 256 MiB.</p>
            </div>
          </div>
          <label className="file-picker">
            <FileArchive size={18} />
            <span>{uploading ? "Inspecting archive..." : "Choose a CBZ or CBR file"}</span>
            <input
              type="file"
              accept=".cbz,.cbr,application/zip,application/vnd.rar,application/x-rar-compressed"
              disabled={uploading}
              onChange={(event) => inspectComic(event.target.files?.[0])}
            />
          </label>
          {uploadError && <p className="error-message" role="alert">{uploadError}</p>}
        </section>

        {inspection && (
          <section className="inspection-panel" aria-live="polite">
            <div className="inspection-title">
              <div>
                <p className="eyebrow">ARCHIVE INSPECTION COMPLETE</p>
                <h2>{inspection.filename}</h2>
              </div>
              <span className="valid-pill"><CheckCircle2 size={15} /> Read successfully</span>
            </div>
            <div className="inspection-stats">
              <div><span>Format</span><strong>{inspection.archive_type.toUpperCase()}</strong></div>
              <div><span>Pages</span><strong>{inspection.page_count}</strong></div>
              <div><span>Archive entries</span><strong>{inspection.entry_count}</strong></div>
              <div><span>File size</span><strong>{(inspection.file_size_bytes / (1024 * 1024)).toFixed(1)} MiB</strong></div>
            </div>
            <div className="inspection-detail">
              <span className="detail-label">Cover page entry</span>
              <strong>{inspection.cover_entry ?? "No image pages found"}</strong>
            </div>
            <div className="metadata-heading">
              <h3>Embedded ComicInfo.xml</h3>
              <span>{inspection.metadata_source ?? "Not present"}</span>
            </div>
            {metadataRows.length > 0 ? (
              <dl className="metadata-grid">
                {metadataRows.map(([key, value]) => (
                  <div key={key}><dt>{key.replace(/_/g, " ")}</dt><dd>{value}</dd></div>
                ))}
              </dl>
            ) : (
              <p className="muted metadata-empty">No supported metadata fields were found in this archive.</p>
            )}
          </section>
        )}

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
            <span className="card-note">{apiStatus ? "Version " + apiStatus.version : "Waiting for backend"}</span>
          </article>
          <article className="status-card">
            <span className="card-label">Backend</span>
            <strong>{apiStatus ? "Online" : apiError ? "Unavailable" : "Checking"}</strong>
            <span className="card-note">{apiError ?? "FastAPI service connection"}</span>
          </article>
          <article className="status-card">
            <span className="card-label">Current milestone</span>
            <strong>Phase 2</strong>
            <span className="card-note">CBZ and CBR archive inspection</span>
          </article>
        </div>

        <p className="footer-note">Comic identification, cover previews, additional archive formats, and safe metadata writing are planned next.</p>
      </section>
    </main>
  );
}
