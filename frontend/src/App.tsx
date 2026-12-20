import { useEffect, useMemo, useState } from "react";
import { BookOpen, CheckCircle2, ChevronLeft, FileArchive, Folder, RefreshCw, Search, ShieldCheck } from "lucide-react";

type ApiStatus = { name: string; version: string; phase: string };
type Entry = { name: string; path: string; kind: "directory" | "file"; size_bytes?: number };
type BrowseResult = { path: string; parent: string | null; entries: Entry[]; truncated: boolean };
type Inspection = {
  filename: string; archive_type: string; valid: boolean; entry_count: number;
  page_count: number; cover_entry: string | null; file_size_bytes: number;
  metadata_source: string | null; metadata: Record<string, string | null> | null;
};
type InspectionResult = { path: string; ok: boolean; inspection?: Inspection; error?: string };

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
          <div className="connection"><span className={apiStatus ? "status-dot online" : "status-dot"} />{apiStatus ? "API connected" : apiError ? "API unavailable" : "Connecting"}</div>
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
          <section className="inspection-panel" aria-live="polite">
            <div className="inspection-title"><div><p className="eyebrow">INSPECTION RESULTS</p><h2>{results.length} comic{results.length === 1 ? "" : "s"}</h2>{resultNotice && <p className="muted result-notice">{resultNotice}</p>}</div><span className="valid-pill"><CheckCircle2 size={15} /> Read-only</span></div>
            {results.map((item) => (
              <article className="result-item" key={item.path}>
                <div className="result-heading"><strong>{item.path}</strong><span className={item.ok ? "result-ok" : "result-error"}>{item.ok ? "Inspected" : "Failed"}</span></div>
                {item.ok && item.inspection ? (
                  <>
                    <div className="inspection-stats">
                      <div><span>Format</span><strong>{item.inspection.archive_type.toUpperCase()}</strong></div>
                      <div><span>Pages</span><strong>{item.inspection.page_count}</strong></div>
                      <div><span>File size</span><strong>{formatSize(item.inspection.file_size_bytes)}</strong></div>
                    </div>
                    <div className="metadata-heading"><h3>Embedded ComicInfo.xml</h3><span>{item.inspection.metadata_source ?? "Not present"}</span></div>
                    {item.inspection.metadata && Object.entries(item.inspection.metadata).filter(([, value]) => value).length > 0 ? (
                      <dl className="metadata-grid">{Object.entries(item.inspection.metadata).filter(([, value]) => value).map(([key, value]) => <div key={key}><dt>{key.replace(/_/g, " ")}</dt><dd>{value}</dd></div>)}</dl>
                    ) : <p className="muted metadata-empty">No supported embedded metadata found.</p>}
                  </>
                ) : <p className="error-message">{item.error}</p>}
              </article>
            ))}
          </section>
        )}
        <p className="footer-note">Folder selection and individual file selection are supported. Automatic and scheduled scanning are not enabled.</p>
      </section>
    </main>
  );
}
