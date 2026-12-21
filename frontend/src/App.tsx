import { useEffect, useMemo, useState } from "react";
import { BookOpen, CheckCircle2, ChevronLeft, Database, FileArchive, Folder, RefreshCw, Search, ShieldCheck, X } from "lucide-react";

type ApiStatus = { name: string; version: string; phase: string };
type Entry = { name: string; path: string; kind: "directory" | "file"; size_bytes?: number };
type BrowseResult = { path: string; parent: string | null; entries: Entry[]; truncated: boolean };
type Inspection = {
  filename: string; archive_type: string; valid: boolean; entry_count: number;
  page_count: number; cover_entry: string | null; file_size_bytes: number;
  metadata_source: string | null; metadata: Record<string, string | null> | null;
};
type InspectionResult = { path: string; ok: boolean; inspection?: Inspection; error?: string };
type CacheStats = { total_entries: number; total_bytes: number; max_bytes: number; database: string; last_cleanup_at?: string | null; categories: Record<string, { entries: number; bytes: number; retention_days: number; next_expiry?: string }> };

function formatSize(bytes = 0) {
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + " KiB";
  return (bytes / (1024 * 1024)).toFixed(1) + " MiB";
}

export default function App() {
  const [apiStatus, setApiStatus] = useState<ApiStatus | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [browse, setBrowse] = useState<BrowseResult | null>(null);
  const [path, setPath] = useState(".");
  const [selected, setSelected] = useState<string[]>([]);
  const [results, setResults] = useState<InspectionResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [inspecting, setInspecting] = useState(false);
  const [resultNotice, setResultNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeResultPath, setActiveResultPath] = useState<string | null>(null);
  const [detailTab, setDetailTab] = useState<"overview" | "metadata" | "archive">("overview");
  const [cacheOpen, setCacheOpen] = useState(false);
  const [cacheStats, setCacheStats] = useState<CacheStats | null>(null);
  const [cacheBusy, setCacheBusy] = useState(false);
  const [cacheError, setCacheError] = useState<string | null>(null);
  const activeResult = results.find((item) => item.path === activeResultPath) ?? null;

  useEffect(() => {
    if (!activeResultPath) return;
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") setActiveResultPath(null);
    }
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [activeResultPath]);

  async function loadCacheStats() {
    setCacheBusy(true);
    setCacheError(null);
    try {
      const response = await fetch("/api/cache");
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Unable to load cache information.");
      setCacheStats(payload as CacheStats);
    } catch (reason) {
      setCacheError(reason instanceof Error ? reason.message : "Unable to load cache information.");
    } finally {
      setCacheBusy(false);
    }
  }

  async function runCacheAction(url: string, method: "POST" | "DELETE") {
    setCacheBusy(true);
    setCacheError(null);
    try {
      const response = await fetch(url, { method });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Cache operation failed.");
      setCacheStats(payload.stats as CacheStats);
    } catch (reason) {
      setCacheError(reason instanceof Error ? reason.message : "Cache operation failed.");
    } finally {
      setCacheBusy(false);
    }
  }

  async function loadDirectory(nextPath: string) {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch("/api/files?path=" + encodeURIComponent(nextPath));
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Unable to browse mapped comics.");
      setBrowse(payload as BrowseResult);
      setPath(nextPath);
      setSelected([]);
      setResults([]);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to browse mapped comics.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetch("/api/status").then((response) => {
      if (!response.ok) throw new Error("API returned " + response.status);
      return response.json() as Promise<ApiStatus>;
    }).then(setApiStatus).catch((reason: Error) => setApiError(reason.message));
    void loadDirectory(".");
  }, []);

  const files = useMemo(() => browse?.entries.filter((entry) => entry.kind === "file") ?? [], [browse]);
  const allSelected = files.length > 0 && files.every((entry) => selected.includes(entry.path));

  function toggleFile(filePath: string) {
    setSelected((current) => {
      if (current.includes(filePath)) return current.filter((item) => item !== filePath);
      if (current.length >= 100) {
        setError("Select up to 100 individual comics per inspection. Inspect a folder recursively for larger selections.");
        return current;
      }
      setError(null);
      return [...current, filePath];
    });
  }

  async function inspectSelected() {
    if (!selected.length) return;
    setInspecting(true);
    setError(null);
    setResults([]);
    setResultNotice(null);
    try {
      const response = await fetch("/api/comics/inspect-mapped", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ paths: selected }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Inspection request failed.");
      setResults(payload.results as InspectionResult[]);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to inspect selected comics.");
    } finally {
      setInspecting(false);
    }
  }

  async function inspectCurrentFolder() {
    setInspecting(true);
    setError(null);
    setResults([]);
    setResultNotice(null);
    try {
      const response = await fetch("/api/comics/inspect-folder", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Folder inspection failed.");
      setResults(payload.results as InspectionResult[]);
      setResultNotice(payload.truncated
        ? "Found more than 100 comics. Showing the first 100. Narrow the folder selection to inspect the rest."
        : "Found " + payload.total_found + " comic file(s) recursively in this folder.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to inspect this folder.");
    } finally {
      setInspecting(false);
    }
  }

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark"><BookOpen size={21} /></div><span>ComicSmith</span></div>
        <nav aria-label="Main navigation">
          <a className="nav-item active" href="#"><Folder size={18} /> Browse comics</a>
          <a className="nav-item disabled" href="#" aria-disabled="true"><Search size={18} /> Identify comics</a>
        </nav>
        <div className="sidebar-footer">Metadata and scraping workspace</div>
      </aside>

      <section className="content">
        <header className="topbar">
          <div><p className="eyebrow">MAPPED COMIC FOLDERS</p><h1>Browse your comics</h1></div>
          <div className="topbar-tools"><button className="secondary-button" onClick={() => { setCacheOpen(true); void loadCacheStats(); }}><Database size={15} /> Cache settings</button><div className="connection"><span className={apiStatus ? "status-dot online" : "status-dot"} />{apiStatus ? "API connected" : apiError ? "API unavailable" : "Connecting"}</div></div>
        </header>

        <section className="welcome-card">
          <div className="welcome-icon"><ShieldCheck size={24} /></div>
          <div>
            <p className="eyebrow">READ-ONLY ACCESS</p>
            <h2>Choose a folder or individual comics.</h2>
            <p className="muted">ComicSmith browses the folder mapped into the container at /comics. Open a folder to browse inside it, or select individual CBZ and CBR files and inspect them directly. Nothing is uploaded through your browser, and the comic files are not modified.</p>
          </div>
        </section>

        <section className="browser-panel">
          <div className="browser-heading">
            <div><p className="eyebrow">MAPPED DIRECTORY</p><h2>{path === "." ? "Comics root" : path}</h2></div>
            <button className="secondary-button" onClick={() => loadDirectory(path)} disabled={loading}><RefreshCw size={15} /> Refresh</button>
          </div>
          <div className="breadcrumb">
            <button onClick={() => loadDirectory(".")}>Comics</button>
            {path !== "." && <><span>/</span><span>{path}</span></>}
          </div>
          {browse && files.length > 0 && (
            <div className="selection-toolbar">
              <label><input type="checkbox" checked={allSelected} onChange={(event) => { setSelected(event.target.checked ? files.slice(0, 100).map((entry) => entry.path) : []); setError(null); }} /> Select up to 100 files in this folder</label>
              <span>{selected.length} selected</span>
            </div>
          )}
          {loading ? <p className="muted browser-message">Loading mapped directory...</p> : browse?.entries.length ? (
            <div className="file-list">
              {browse.entries.map((entry) => (
                <div className="file-row" key={entry.path}>
                  {entry.kind === "file" ? <input aria-label={"Select " + entry.name} type="checkbox" checked={selected.includes(entry.path)} onChange={() => toggleFile(entry.path)} /> : <span className="folder-spacer" />}
                  {entry.kind === "directory" ? <Folder size={18} className="folder-icon" /> : <FileArchive size={18} className="file-icon" />}
                  {entry.kind === "directory" ? (
                    <button className="entry-name folder-link" onClick={() => loadDirectory(entry.path)}>{entry.name}</button>
                  ) : <span className="entry-name">{entry.name}</span>}
                  <span className="entry-size">{entry.kind === "file" ? formatSize(entry.size_bytes) : "Folder"}</span>
                </div>
              ))}
            </div>
          ) : <p className="muted browser-message">No folders or CBZ/CBR files found here.</p>}
          {browse?.truncated && <p className="muted browser-message">Showing the first 1,000 entries. Open a subfolder to narrow the list.</p>}
          {error && <p className="error-message" role="alert">{error}</p>}
          <div className="browser-footer">
            <button className="secondary-button" onClick={() => browse?.parent && loadDirectory(browse.parent)} disabled={!browse?.parent || loading}><ChevronLeft size={15} /> Parent folder</button>
            <div className="browser-actions">
              <button className="secondary-button" onClick={inspectCurrentFolder} disabled={loading || inspecting}>{inspecting ? "Inspecting..." : "Inspect this folder recursively"}</button>
              <button className="primary-button" onClick={inspectSelected} disabled={!selected.length || inspecting}>Inspect selected files ({selected.length})</button>
            </div>
          </div>
        </section>

        {results.length > 0 && (
          <section className="inspection-panel results-panel" aria-live="polite">
            <div className="inspection-title">
              <div><p className="eyebrow">INSPECTION RESULTS</p><h2>{results.length} comic{results.length === 1 ? "" : "s"} inspected</h2>{resultNotice && <p className="muted result-notice">{resultNotice}</p>}</div>
              <span className="valid-pill"><CheckCircle2 size={15} /> Read-only</span>
            </div>
            <div className="result-list">
              {results.map((item) => (
                <button className="result-card" key={item.path} onClick={() => { setActiveResultPath(item.path); setDetailTab("overview"); }}>
                  <span className="result-card-icon"><FileArchive size={19} /></span>
                  <span className="result-card-main">
                    <strong>{item.path}</strong>
                    <span>{item.ok && item.inspection ? `${item.inspection.archive_type.toUpperCase()} · ${item.inspection.page_count} pages · ${formatSize(item.inspection.file_size_bytes)}` : item.error ?? "Inspection failed"}</span>
                  </span>
                  <span className={item.ok ? "result-ok" : "result-error"}>{item.ok ? "View details" : "View error"}</span>
                </button>
              ))}
            </div>
          </section>
        )}

        {activeResult && (
          <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setActiveResultPath(null); }}>
            <section className="detail-modal" role="dialog" aria-modal="true" aria-labelledby="detail-title">
              <header className="modal-header">
                <div><p className="eyebrow">COMIC INSPECTION</p><h2 id="detail-title">{activeResult.path.split("/").pop()}</h2><p className="modal-subtitle">{activeResult.path}</p></div>
                <button className="icon-button" aria-label="Close details" onClick={() => setActiveResultPath(null)}><X size={19} /></button>
              </header>
              <nav className="modal-tabs" aria-label="Inspection detail sections">
                <button className={detailTab === "overview" ? "active" : ""} onClick={() => setDetailTab("overview")}>Overview</button>
                <button className={detailTab === "metadata" ? "active" : ""} onClick={() => setDetailTab("metadata")}>Metadata</button>
                <button className={detailTab === "archive" ? "active" : ""} onClick={() => setDetailTab("archive")}>Archive</button>
              </nav>
              <div className="modal-content">
                {!activeResult.ok || !activeResult.inspection ? (
                  <p className="error-message">{activeResult.error ?? "Inspection failed."}</p>
                ) : detailTab === "overview" ? (
                  <>
                    <div className="modal-status"><CheckCircle2 size={17} /> Archive inspected successfully, source file unchanged.</div>
                    <div className="cover-preview-wrap">
                      <img className="cover-preview" src={"/api/comics/cover-preview?path=" + encodeURIComponent(activeResult.path)} alt={"Cover preview for " + activeResult.path.split("/").pop()} />
                      <span>Embedded cover preview</span>
                    </div>
                    <div className="inspection-stats">
                      <div><span>Format</span><strong>{activeResult.inspection.archive_type.toUpperCase()}</strong></div>
                      <div><span>Pages</span><strong>{activeResult.inspection.page_count}</strong></div>
                      <div><span>File size</span><strong>{formatSize(activeResult.inspection.file_size_bytes)}</strong></div>
                    </div>
                    <div className="detail-facts">
                      <div><span>Archive entries</span><strong>{activeResult.inspection.entry_count}</strong></div>
                      <div><span>Metadata source</span><strong>{activeResult.inspection.metadata_source ?? "No ComicInfo.xml found"}</strong></div>
                      <div><span>Cover entry</span><strong>{activeResult.inspection.cover_entry ?? "Not identified"}</strong></div>
                    </div>
                  </>
                ) : detailTab === "metadata" ? (
                  <>
                    <div className="metadata-heading"><h3>Embedded ComicInfo.xml</h3><span>{activeResult.inspection.metadata_source ?? "Not present"}</span></div>
                    {activeResult.inspection.metadata && Object.entries(activeResult.inspection.metadata).filter(([, value]) => value).length > 0 ? (
                      <dl className="metadata-grid">{Object.entries(activeResult.inspection.metadata).filter(([, value]) => value).map(([key, value]) => <div key={key}><dt>{key.replace(/_/g, " ")}</dt><dd>{value}</dd></div>)}</dl>
                    ) : <p className="muted metadata-empty">No supported embedded metadata found.</p>}
                  </>
                ) : (
                  <div className="detail-facts">
                    <div><span>Archive format</span><strong>{activeResult.inspection.archive_type.toUpperCase()}</strong></div>
                    <div><span>Total entries</span><strong>{activeResult.inspection.entry_count}</strong></div>
                    <div><span>Image pages</span><strong>{activeResult.inspection.page_count}</strong></div>
                    <div><span>Cover candidate</span><strong>{activeResult.inspection.cover_entry ?? "Not identified"}</strong></div>
                    <div><span>Original file</span><strong>Read-only, not modified</strong></div>
                  </div>
                )}
              </div>
              <footer className="modal-footer"><span>Details are read-only in this build.</span><button className="secondary-button" onClick={() => setActiveResultPath(null)}>Close</button></footer>
            </section>
          </div>
        )}
        {cacheOpen && (
          <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setCacheOpen(false); }}>
            <section className="detail-modal cache-modal" role="dialog" aria-modal="true" aria-labelledby="cache-title">
              <header className="modal-header">
                <div><p className="eyebrow">APPLICATION STORAGE</p><h2 id="cache-title">Cache management</h2><p className="modal-subtitle">Temporary provider data and generated cover thumbnails. Comic files and application settings are never deleted here.</p></div>
                <button className="icon-button" aria-label="Close cache settings" onClick={() => setCacheOpen(false)}><X size={19} /></button>
              </header>
              <div className="modal-content">
                {cacheError && <p className="error-message" role="alert">{cacheError}</p>}
                {cacheStats ? (
                  <>
                    <div className="cache-summary">
                      <div><span>Cache size</span><strong>{formatSize(cacheStats.total_bytes)}</strong></div>
                      <div><span>Entries</span><strong>{cacheStats.total_entries}</strong></div>
                      <div><span>Maximum size</span><strong>{formatSize(cacheStats.max_bytes)}</strong></div>
                    </div>
                    <p className="cache-location">SQLite database: {cacheStats.database}<br />Last cleanup: {cacheStats.last_cleanup_at ? new Date(cacheStats.last_cleanup_at).toLocaleString() : "Not yet run"}</p>
                    <div className="cache-category-list">
                      {Object.entries(cacheStats.categories).map(([category, info]) => (
                        <div className="cache-category" key={category}>
                          <div><strong>{category.replace(/_/g, " ")}</strong><span>{info.entries} entries · {formatSize(info.bytes)} · {info.retention_days} day retention</span></div>
                          <button className="secondary-button" disabled={cacheBusy || info.entries === 0} onClick={() => void runCacheAction("/api/cache/" + category, "DELETE")}>Clear</button>
                        </div>
                      ))}
                    </div>
                  </>
                ) : <p className="muted">{cacheBusy ? "Loading cache information..." : "Cache information is unavailable."}</p>}
              </div>
              <footer className="modal-footer cache-footer">
                <button className="secondary-button" disabled={cacheBusy} onClick={() => void runCacheAction("/api/cache/cleanup", "POST")}> {cacheBusy ? "Working..." : "Run cleanup now"} </button>
                <button className="secondary-button danger-button" disabled={cacheBusy || !cacheStats?.total_entries} onClick={() => { if (window.confirm("Clear all ComicSmith cache entries? Comic files, settings, and backups will not be affected.")) void runCacheAction("/api/cache", "DELETE"); }}>Clear all cache</button>
                <button className="secondary-button" onClick={() => setCacheOpen(false)}>Close</button>
              </footer>
            </section>
          </div>
        )}
        <p className="footer-note">Folder selection and individual file selection are supported. Automatic and scheduled scanning are not enabled.</p>
      </section>
    </main>
  );
}
