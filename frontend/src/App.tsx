import { useEffect, useMemo, useState } from "react";
import { BookOpen, CheckCircle2, ChevronLeft, Database, FileArchive, FilePlus2, Folder, FolderOpen, RefreshCw, Search, X } from "lucide-react";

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
type PickerMode = "files" | "directory" | null;

function formatSize(bytes = 0) {
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + " KiB";
  return (bytes / (1024 * 1024)).toFixed(1) + " MiB";
}

export default function App() {
  const [apiStatus, setApiStatus] = useState<ApiStatus | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [pickerMode, setPickerMode] = useState<PickerMode>(null);
  const [pickerBrowse, setPickerBrowse] = useState<BrowseResult | null>(null);
  const [pickerPath, setPickerPath] = useState(".");
  const [pickerSelection, setPickerSelection] = useState<string[]>([]);
  const [pickerLoading, setPickerLoading] = useState(false);
  const [pickerError, setPickerError] = useState<string | null>(null);
  const [results, setResults] = useState<InspectionResult[]>([]);
  const [activeResultPath, setActiveResultPath] = useState<string | null>(null);
  const [inspecting, setInspecting] = useState(false);
  const [resultNotice, setResultNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [cacheOpen, setCacheOpen] = useState(false);
  const [cacheStats, setCacheStats] = useState<CacheStats | null>(null);
  const [cacheBusy, setCacheBusy] = useState(false);
  const [cacheError, setCacheError] = useState<string | null>(null);
  const activeResult = results.find((item) => item.path === activeResultPath) ?? results[0] ?? null;

  useEffect(() => {
    fetch("/api/status").then((response) => {
      if (!response.ok) throw new Error("API returned " + response.status);
      return response.json() as Promise<ApiStatus>;
    }).then(setApiStatus).catch((reason: Error) => setApiError(reason.message));
  }, []);

  useEffect(() => {
    if (!pickerMode && !cacheOpen) return;
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setPickerMode(null);
        setCacheOpen(false);
      }
    }
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [pickerMode, cacheOpen]);

  async function browseTo(nextPath: string) {
    setPickerLoading(true);
    setPickerError(null);
    try {
      const response = await fetch("/api/files?path=" + encodeURIComponent(nextPath));
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Unable to browse mapped comics.");
      setPickerBrowse(payload as BrowseResult);
      setPickerPath(nextPath);
    } catch (reason) {
      setPickerError(reason instanceof Error ? reason.message : "Unable to browse mapped comics.");
    } finally {
      setPickerLoading(false);
    }
  }

  function openPicker(mode: Exclude<PickerMode, null>) {
    setPickerMode(mode);
    setPickerSelection([]);
    setPickerError(null);
    void browseTo(".");
  }

  const pickerFiles = useMemo(() => pickerBrowse?.entries.filter((entry) => entry.kind === "file") ?? [], [pickerBrowse]);

  function togglePickerFile(filePath: string) {
    setPickerSelection((current) => {
      if (current.includes(filePath)) return current.filter((item) => item !== filePath);
      if (current.length >= 100) {
        setPickerError("Select up to 100 comics at a time. Use Open dir for larger folders.");
        return current;
      }
      return [...current, filePath];
    });
  }

  async function inspectPaths(paths: string[]) {
    if (!paths.length) return;
    setInspecting(true);
    setError(null);
    setResults([]);
    setActiveResultPath(null);
    setResultNotice(null);
    try {
      const response = await fetch("/api/comics/inspect-mapped", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ paths }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Inspection request failed.");
      const inspected = payload.results as InspectionResult[];
      setResults(inspected);
      setActiveResultPath(inspected.find((item) => item.ok)?.path ?? inspected[0]?.path ?? null);
      setResultNotice(inspected.length + " file(s) inspected.");
      setPickerMode(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to inspect selected comics.");
    } finally {
      setInspecting(false);
    }
  }

  async function inspectDirectory() {
    setInspecting(true);
    setError(null);
    setResults([]);
    setActiveResultPath(null);
    setResultNotice(null);
    try {
      const response = await fetch("/api/comics/inspect-folder", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path: pickerPath }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Folder inspection failed.");
      const inspected = payload.results as InspectionResult[];
      setResults(inspected);
      setActiveResultPath(inspected.find((item) => item.ok)?.path ?? inspected[0]?.path ?? null);
      setResultNotice(payload.truncated
        ? "More than 100 comics found. Showing the first 100."
        : "Found " + payload.total_found + " comic file(s) recursively.");
      setPickerMode(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to inspect this folder.");
    } finally {
      setInspecting(false);
    }
  }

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

  const metadata = activeResult?.inspection?.metadata
    ? Object.entries(activeResult.inspection.metadata).filter(([, value]) => value)
    : [];

  return (
    <main className="app-shell">
      <section className="content workspace-content">
        <header className="topbar workspace-topbar">
          <div className="brand"><div className="brand-mark"><BookOpen size={21} /></div><span>ComicSmith</span></div>
          <nav className="menu-actions" aria-label="Main menu">
            <button className="primary-button" onClick={() => openPicker("files")}><FilePlus2 size={16} /> Open files</button>
            <button className="secondary-button" onClick={() => openPicker("directory")}><FolderOpen size={16} /> Open dir</button>
            <button className="secondary-button" onClick={() => { setCacheOpen(true); void loadCacheStats(); }}><Database size={15} /> Cache settings</button>
            <div className="connection"><span className={apiStatus ? "status-dot online" : "status-dot"} />{apiStatus ? "API connected" : apiError ? "API unavailable" : "Connecting"}</div>
          </nav>
        </header>

        <div className="workspace-heading">
          <div><p className="eyebrow">COMIC METADATA WORKSPACE</p><h1>Comic inspection</h1><p className="muted">Choose comics from the mapped /comics directory. Files are read directly from the mount and are never uploaded through the browser.</p></div>
          {inspecting && <span className="working-indicator"><RefreshCw size={14} /> Inspecting...</span>}
        </div>

        {error && <p className="error-message" role="alert">{error}</p>}
        {resultNotice && <p className="muted result-notice">{resultNotice}</p>}
        <section className="workspace-columns">
          <aside className="selected-files-panel">
            <div className="column-heading"><div><p className="eyebrow">SELECTION</p><h2>Selected files</h2></div><span className="count-pill">{results.length}</span></div>
            {results.length ? (
              <div className="selected-file-list">
                {results.map((item) => (
                  <button className={"selected-file" + (activeResult?.path === item.path ? " active" : "")} key={item.path} onClick={() => setActiveResultPath(item.path)}>
                    <FileArchive size={18} />
                    <span><strong>{item.path.split("/").pop()}</strong><small>{item.ok && item.inspection ? item.inspection.archive_type.toUpperCase() + " · " + item.inspection.page_count + " pages" : item.error ?? "Inspection failed"}</small></span>
                    {item.ok ? <CheckCircle2 size={15} className="file-valid" /> : <X size={15} className="file-invalid" />}
                  </button>
                ))}
              </div>
            ) : (
              <div className="empty-selection"><Folder size={30} /><strong>No comics selected</strong><span>Use Open files to choose individual issues, or Open dir to inspect a folder recursively.</span></div>
            )}
          </aside>

          <section className="metadata-panel">
            {activeResult ? (
              !activeResult.ok || !activeResult.inspection ? (
                <div className="metadata-empty-state"><p className="error-message">{activeResult.error ?? "Inspection failed."}</p></div>
              ) : (
                <>
                  <div className="column-heading detail-heading">
                    <div><p className="eyebrow">COMIC DETAILS</p><h2>{activeResult.path.split("/").pop()}</h2><p className="modal-subtitle">{activeResult.path}</p></div>
                    <span className="valid-pill"><CheckCircle2 size={15} /> Read-only</span>
                  </div>
                  <div className="comic-detail-layout">
                    <div className="cover-column">
                      <img className="cover-preview large-cover" src={"/api/comics/cover-preview?path=" + encodeURIComponent(activeResult.path)} alt={"Cover preview for " + activeResult.path.split("/").pop()} />
                      <span>Embedded cover</span>
                    </div>
                    <div className="comic-metadata">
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
                      <div className="metadata-heading"><h3>Embedded ComicInfo.xml</h3><span>{activeResult.inspection.metadata_source ?? "Not present"}</span></div>
                      {metadata.length ? (
                        <dl className="metadata-grid">{metadata.map(([key, value]) => <div key={key}><dt>{key.replace(/_/g, " ")}</dt><dd>{value}</dd></div>)}</dl>
                      ) : <p className="muted metadata-empty">No supported embedded metadata found.</p>}
                    </div>
                  </div>
                </>
              )
            ) : (
              <div className="metadata-empty-state"><Search size={30} /><strong>Metadata and cover preview</strong><span>After you open files or a directory, select an issue here to view its cover and embedded metadata.</span></div>
            )}
          </section>
        </section>

        <p className="footer-note">Manual selection only. ComicSmith does not automatically or periodically scan your folders.</p>
      </section>

      {pickerMode && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setPickerMode(null); }}>
          <section className="detail-modal picker-modal" role="dialog" aria-modal="true" aria-labelledby="picker-title">
            <header className="modal-header">
              <div><p className="eyebrow">MAPPED COMIC DIRECTORY</p><h2 id="picker-title">{pickerMode === "files" ? "Open files" : "Open directory"}</h2><p className="modal-subtitle">Browsing inside the read-only /comics mount.</p></div>
              <button className="icon-button" aria-label="Close file picker" onClick={() => setPickerMode(null)}><X size={19} /></button>
            </header>
            <div className="picker-location"><button onClick={() => void browseTo(".")}>Comics root</button><span>/</span><strong>{pickerPath === "." ? " " : pickerPath}</strong></div>
            <div className="picker-toolbar">
              <button className="secondary-button" onClick={() => pickerBrowse?.parent && void browseTo(pickerBrowse.parent)} disabled={!pickerBrowse?.parent || pickerLoading}><ChevronLeft size={15} /> Parent</button>
              <button className="secondary-button" onClick={() => void browseTo(pickerPath)} disabled={pickerLoading}><RefreshCw size={14} /> Refresh</button>
            </div>
            {pickerError && <p className="error-message picker-error" role="alert">{pickerError}</p>}
            <div className="picker-list">
              {pickerLoading ? <p className="muted browser-message">Loading mapped directory...</p> : pickerBrowse?.entries.length ? pickerBrowse.entries.map((entry) => (
                <div className="file-row" key={entry.path}>
                  {entry.kind === "directory" ? (
                    <><Folder size={18} className="folder-icon" /><button className="entry-name folder-link" onClick={() => void browseTo(entry.path)}>{entry.name}</button><span className="entry-size">Folder</span></>
                  ) : pickerMode === "files" ? (
                    <><input type="checkbox" aria-label={"Select " + entry.name} checked={pickerSelection.includes(entry.path)} onChange={() => togglePickerFile(entry.path)} /><FileArchive size={18} className="file-icon" /><span className="entry-name">{entry.name}</span><span className="entry-size">{formatSize(entry.size_bytes)}</span></>
                  ) : <><span className="folder-spacer" /><FileArchive size={18} className="file-icon" /><span className="entry-name muted">{entry.name}</span></>}
                </div>
              )) : <p className="muted browser-message">No folders or supported comic files found here.</p>}
            </div>
            {pickerBrowse?.truncated && <p className="muted picker-hint">Showing the first 1,000 entries. Open a subfolder to narrow the list.</p>}
            <footer className="modal-footer picker-footer">
              <span>{pickerMode === "files" ? pickerSelection.length + " file(s) selected" : "Current folder: " + (pickerPath === "." ? "Comics root" : pickerPath)}</span>
              {pickerMode === "files" ? (
                <button className="primary-button" disabled={!pickerSelection.length || inspecting} onClick={() => void inspectPaths(pickerSelection)}>{inspecting ? "Inspecting..." : "Open selected files"}</button>
              ) : (
                <button className="primary-button" disabled={pickerLoading || inspecting} onClick={() => void inspectDirectory()}>{inspecting ? "Inspecting..." : "Open this directory"}</button>
              )}
            </footer>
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
              <button className="secondary-button" disabled={cacheBusy} onClick={() => void runCacheAction("/api/cache/cleanup", "POST")}>{cacheBusy ? "Working..." : "Run cleanup now"}</button>
              <button className="secondary-button danger-button" disabled={cacheBusy || !cacheStats?.total_entries} onClick={() => { if (window.confirm("Clear all ComicSmith cache entries? Comic files, settings, and backups will not be affected.")) void runCacheAction("/api/cache", "DELETE"); }}>Clear all cache</button>
              <button className="secondary-button" onClick={() => setCacheOpen(false)}>Close</button>
            </footer>
          </section>
        </div>
      )}
    </main>
  );
}
