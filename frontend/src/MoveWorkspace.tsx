import { useEffect, useRef, useState } from "react";
import { ChevronLeft, FileArchive, Folder, RefreshCw, X } from "lucide-react";
import ConfirmDialog from "./ConfirmDialog";
import StartButton from "./components/actions/StartButton";
import { useActivity } from "./activity/ActivityContext";

type BrowseEntry = { name: string; path: string; kind: "directory" | "file"; size_bytes?: number };
type BrowseResult = {
  path: string;
  parent: string | null;
  session_id: string;
  entries: BrowseEntry[];
  offset: number;
  limit: number;
  total: number;
  has_more: boolean;
};
type MoveRow = {
  path: string;
  old_name: string;
  series: string | null;
  remembered_destination: string | null;
  destination: string | null;
  new_path: string | null;
  ok: boolean;
  unchanged: boolean;
  error: string | null;
};
type MovedPath = { old_path: string; path: string };
type CompletedMoveRow = { path: string; old_name: string; series: string | null; destination: string | null; new_path: string | null };

type Props = {
  paths: string[];
  pendingCount: number;
  onClose: () => void;
  onMoved: (moved: MovedPath[], unchanged: string[]) => void | Promise<void>;
  onOperationBusyChange?: (operationId: string, busy: boolean) => void;
  startRequest?: number;
  refreshRequest?: number;
  onStartAvailabilityChange?: (disabled: boolean) => void;
  onRefreshAvailabilityChange?: (disabled: boolean) => void;
  modal?: boolean;
};

export default function MoveWorkspace({ paths, pendingCount, onClose, onMoved, onOperationBusyChange, startRequest = 0, refreshRequest = 0, onStartAvailabilityChange, onRefreshAvailabilityChange, modal = false }: Props) {
  const { startActivity, updateActivity, finishActivity } = useActivity();
  const [rows, setRows] = useState<MoveRow[]>([]);
  const [completedRows, setCompletedRows] = useState<CompletedMoveRow[]>([]);
  const [overrides, setOverrides] = useState<Record<string, string>>({});
  const [previewBusy, setPreviewBusy] = useState(false);
  const [moveBusy, setMoveBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmMove, setConfirmMove] = useState(false);
  const [pickerForPath, setPickerForPath] = useState<string | null>(null);
  const [applyToAllInSeries, setApplyToAllInSeries] = useState(true);
  const [browsePath, setBrowsePath] = useState(".");
  const [browseResult, setBrowseResult] = useState<BrowseResult | null>(null);
  const [browseOffset, setBrowseOffset] = useState(0);
  const [browseBusy, setBrowseBusy] = useState(false);
  const [browseError, setBrowseError] = useState<string | null>(null);
  const previewRequest = useRef(0);
  const lastStartRequest = useRef(startRequest);
  const lastRefreshRequest = useRef(refreshRequest);
  const pathsKey = JSON.stringify(paths);
  const selectedPaths = new Set(paths);
  const activeOverrides = Object.fromEntries(
    Object.entries(overrides).filter(([path]) => selectedPaths.has(path)),
  );
  const activeOverridesKey = JSON.stringify(activeOverrides);

  async function refreshPreview() {
    const requestId = ++previewRequest.current;
    if (!paths.length || pendingCount > 0) {
      setRows([]);
      setPreviewBusy(false);
      return;
    }
    setPreviewBusy(true);
    setError(null);
    try {
      const response = await fetch("/api/comics/move-preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ paths, destinations: activeOverrides }),
      });
      const payload = await response.json().catch(() => null);
      if (!response.ok || !payload || !Array.isArray(payload.results)) {
        throw new Error(payload?.detail ?? "Unable to preview comic destinations.");
      }
      if (requestId === previewRequest.current) setRows(payload.results as MoveRow[]);
    } catch (reason) {
      if (requestId === previewRequest.current) {
        setError(reason instanceof Error ? reason.message : "Unable to preview comic destinations.");
        setRows([]);
      }
    } finally {
      if (requestId === previewRequest.current) setPreviewBusy(false);
    }
  }

  useEffect(() => {
    setOverrides((current) => {
      const selected = new Set(paths);
      let changed = false;
      const next = { ...current };
      for (const path of Object.keys(next)) {
        if (!selected.has(path)) {
          delete next[path];
          changed = true;
        }
      }
      return changed ? next : current;
    });
  }, [pathsKey]);

  useEffect(() => {
    void refreshPreview();
    // JSON keys make the dependencies stable when the parent recreates arrays.
  }, [pathsKey, activeOverridesKey, pendingCount]);

  async function browseTo(nextPath: string, offset = 0) {
    setBrowseBusy(true);
    setBrowseError(null);
    try {
      const sessionId = browseResult?.path === nextPath ? browseResult.session_id : null;
      const query = new URLSearchParams({ path: nextPath, offset: String(offset), limit: "200" });
      if (sessionId) query.set("session_id", sessionId);
      const url = () => "/api/files?" + query.toString().replace(/\+/g, "%20");
      let response = await fetch(url());
      if (response.status === 410 && sessionId) {
        query.delete("session_id");
        query.set("offset", "0");
        response = await fetch(url());
        offset = 0;
      }
      const payload = await response.json().catch(() => null);
      if (!response.ok || !payload || typeof payload !== "object") {
        throw new Error(payload?.detail ?? `Unable to browse destination folders (HTTP ${response.status}).`);
      }
      setBrowseResult(payload as BrowseResult);
      setBrowsePath(nextPath);
      setBrowseOffset(offset);
    } catch (reason) {
      setBrowseError(reason instanceof Error ? reason.message : "Unable to browse destination folders.");
    } finally {
      setBrowseBusy(false);
    }
  }

  function openFolderPicker(path: string) {
    setPickerForPath(path);
    setApplyToAllInSeries(true);
    setBrowsePath(".");
    setBrowseResult(null);
    setBrowseOffset(0);
    setBrowseError(null);
    void browseTo(".");
  }

  function chooseCurrentFolder() {
    if (!pickerForPath) return;
    const sourceRow = rows.find((row) => row.path === pickerForPath);
    const matchingSeriesPaths = sourceRow?.series?.trim()
      ? rows
          .filter((row) => row.series?.trim().toLocaleLowerCase() === sourceRow.series?.trim().toLocaleLowerCase())
          .map((row) => row.path)
      : [pickerForPath];
    const pathsToUpdate = applyToAllInSeries && matchingSeriesPaths.length > 1
      ? matchingSeriesPaths
      : [pickerForPath];
    setOverrides((current) => {
      const next = { ...current };
      for (const path of pathsToUpdate) next[path] = browsePath;
      return next;
    });
    setPickerForPath(null);
  }

  async function applyMove() {
    if (moveBusy || !rows.length || rows.some((row) => !row.ok) || !rows.some((row) => !row.unchanged)) return;
    setMoveBusy(true);
    onOperationBusyChange?.("move", true);
    setError(null);
    setConfirmMove(false);
    const count = rows.filter((row) => row.ok && !row.unchanged).length;
    const activityId = startActivity("Move", `Preparing to move ${count} comic(s)`);
    updateActivity(activityId, { message: `Moving ${count} selected comic(s)`, detail: "Applying the validated destination preview" });
    try {
      const response = await fetch("/api/comics/move", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ paths, destinations: activeOverrides }),
      });
      const payload = await response.json().catch(() => null);
      if (!response.ok || !payload || typeof payload !== "object") {
        throw new Error(payload?.detail ?? `Move failed (HTTP ${response.status}).`);
      }
      if (!payload.ok) {
        setRows(Array.isArray(payload.results) ? payload.results : []);
        throw new Error("One or more destinations changed or became unavailable. Review the updated rows.");
      }
      const moved = Array.isArray(payload.moved) ? payload.moved as MovedPath[] : [];
      const unchanged = Array.isArray(payload.unchanged) ? payload.unchanged as string[] : [];
      const movedRows = new Map(rows.map((row) => [row.path, row]));
      const completedMoves = moved.flatMap((item) => {
        const row = movedRows.get(item.old_path);
        return row ? [{ path: item.path, old_name: row.old_name, series: row.series, destination: row.destination, new_path: item.path }] : [];
      });
      setCompletedRows((current) => [...completedMoves, ...current]);
      await onMoved(moved, unchanged);
      finishActivity(
        activityId,
        "success",
        `Move completed: ${moved.length} comic(s) moved`,
        unchanged.length ? `${moved.length} moved, ${unchanged.length} already in the destination folder` : undefined,
        completedMoves.map((row) => ({ name: row.old_name, path: row.new_path ?? row.path, destination: row.destination })),
      );
      setOverrides({});
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : "Move operation failed.";
      finishActivity(activityId, "error", "Move failed", message);
      setError(message);
    } finally {
      setMoveBusy(false);
      onOperationBusyChange?.("move", false);
    }
  }

  const readyCount = rows.filter((row) => row.ok && !row.unchanged).length;
  const unchangedCount = rows.filter((row) => row.ok && row.unchanged).length;
  useEffect(() => {
    if (startRequest === lastStartRequest.current) return;
    lastStartRequest.current = startRequest;
    if (!previewBusy && !moveBusy && rows.length === paths.length && rows.every((row) => row.ok) && readyCount > 0) setConfirmMove(true);
  }, [startRequest]);
  useEffect(() => {
    if (refreshRequest === lastRefreshRequest.current) return;
    lastRefreshRequest.current = refreshRequest;
    void refreshPreview();
  }, [refreshRequest]);
  useEffect(() => {
    onStartAvailabilityChange?.(previewBusy || moveBusy || rows.length !== paths.length || rows.some((row) => !row.ok) || readyCount === 0);
  }, [previewBusy, moveBusy, rows, paths.length, readyCount, onStartAvailabilityChange]);
  useEffect(() => {
    onRefreshAvailabilityChange?.(previewBusy || moveBusy || !paths.length);
  }, [previewBusy, moveBusy, paths.length, onRefreshAvailabilityChange]);
  const directoryEntries = browseResult?.entries.filter((entry) => entry.kind === "directory") ?? [];

  return (
    <div className="workspace-move-panel">
      <section className="detail-modal rename-modal workspace-embedded-modal" role={modal ? "dialog" : "region"} aria-modal={modal || undefined} aria-labelledby="move-title">
        <header className="modal-header">
          <div>
            <p className="eyebrow">FILE MANAGEMENT</p>
            <h2 id="move-title">Move Workspace</h2>
            <p className="modal-subtitle">Destinations are suggested from each comic's saved ComicInfo.xml Series value. Moving does not change metadata.</p>
          </div>
          <button type="button" className="icon-button" aria-label="Close Move workspace" disabled={moveBusy} onClick={onClose}><X size={19} /></button>
        </header>
        {pendingCount > 0 ? (
          <div className="workspace-tool-empty"><FileArchive size={28} /><strong>Save pending changes first</strong><span>Move uses the saved Series value in ComicInfo.xml. Save or reject pending metadata changes before moving these comics.</span></div>
        ) : paths.length === 0 && completedRows.length === 0 ? (
          <div className="workspace-tool-empty"><FileArchive size={28} /><strong>Select comics to move</strong><span>Choose one or more comics in the selection column, then return here.</span></div>
        ) : (
          <>
            <div className="workspace-move-content">
              {error && <p className="error-message" role="alert">{error}</p>}
              {previewBusy && <p className="muted browser-message" role="status">Loading saved series destinations...</p>}
              {paths.length > 0 && <div className="rename-preview-list move-preview-list">
                {rows.map((row) => (
                  <div className="rename-preview-row move-preview-row" key={row.path}>
                    <div className="move-preview-details">
                      <strong>{row.old_name || row.path.split("/").pop()}</strong>
                      <span className="move-series-destination">
                        {row.series || "No saved Series value in ComicInfo.xml"} <span aria-hidden="true">→</span> {row.remembered_destination || "No saved destination"}
                      </span>
                      {row.new_path && <span>Proposed path: {row.new_path}</span>}
                      {row.error && <small className="rename-conflict">{row.error}</small>}
                    </div>
                    <div className="move-row-actions">
                      <button type="button" className="secondary-button move-folder-button" aria-label="Choose destination folder" title="Choose destination folder" disabled={previewBusy || moveBusy} onClick={() => openFolderPicker(row.path)}><Folder size={16} aria-hidden="true" /></button>
                      <small className={row.unchanged ? "rename-unchanged" : row.ok ? "rename-ready" : "rename-conflict"}>{row.unchanged ? "Already there" : row.ok ? "Ready" : "Needs attention"}</small>
                    </div>
                  </div>
                ))}
              </div>}
              {completedRows.length > 0 && <>
                <h3 className="move-completed-heading">Completed moves</h3>
                <div className="rename-preview-list move-preview-list move-completed-list" aria-label="Completed moves">
                  {completedRows.map((row) => (
                    <div className="rename-preview-row move-preview-row" key={row.path}>
                      <div className="move-preview-details">
                        <strong>{row.old_name}</strong>
                        <span className="move-series-destination">
                          {row.series || "No saved Series value in ComicInfo.xml"} <span aria-hidden="true">→</span> {row.destination || "Unknown"}
                        </span>
                        <span>Moved to: {row.new_path}</span>
                      </div>
                      <div className="move-row-actions"><small className="rename-ready">Moved</small></div>
                    </div>
                  ))}
                </div>
              </>}
            </div>
            {paths.length > 0 && <footer className="modal-footer">
              <span>{previewBusy ? "Checking destinations..." : `${readyCount} ready to move, ${unchangedCount} already there, ${rows.filter((row) => !row.ok).length} need attention`}</span>
              {modal && <>
                <button type="button" className="secondary-button" disabled={previewBusy || moveBusy || !paths.length} onClick={() => void refreshPreview()}>Refresh preview</button>
                <StartButton disabled={previewBusy || moveBusy || rows.length !== paths.length || rows.some((row) => !row.ok) || readyCount === 0} onClick={() => setConfirmMove(true)} />
              </>}
            </footer>}
          </>
        )}
      </section>

      {confirmMove && (
        <ConfirmDialog
          title="Move selected comics?"
          description={`Move ${readyCount} comic(s) to their displayed destination folders? Existing files will not be overwritten. The original paths are restored if a later move in this operation fails.`}
          actions={[
            { label: "Cancel", variant: "secondary", onClick: () => setConfirmMove(false) },
            { label: "Move comics", variant: "primary", onClick: () => void applyMove() },
          ]}
          onClose={() => setConfirmMove(false)}
        />
      )}

      {pickerForPath && (
        <div className="modal-backdrop picker-backdrop move-folder-picker-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget && !browseBusy) setPickerForPath(null); }}>
          <section className="detail-modal picker-modal" role="dialog" aria-modal="true" aria-labelledby="move-folder-picker-title">
            <header className="modal-header">
              <div><p className="eyebrow">MAPPED COMIC DIRECTORY</p><h2 id="move-folder-picker-title">Choose destination folder</h2><p className="modal-subtitle">Choose an existing folder inside the mapped /comics directory.</p></div>
              <button type="button" className="icon-button" aria-label="Close destination folder picker" onClick={() => setPickerForPath(null)}><X size={19} /></button>
            </header>
            <div className="picker-location"><button type="button" disabled={browseBusy} onClick={() => void browseTo(".")}>Comics root</button><span>/</span><strong>{browsePath === "." ? " " : browsePath}</strong></div>
            <div className="picker-toolbar">
              <button type="button" className="secondary-button" onClick={() => browseResult?.parent && void browseTo(browseResult.parent)} disabled={!browseResult?.parent || browseBusy}><ChevronLeft size={15} /> Parent</button>
              <button type="button" className="secondary-button" onClick={() => void browseTo(browsePath)} disabled={browseBusy}><RefreshCw size={14} /> Refresh</button>
            </div>
            {browseError && <p className="error-message picker-error" role="alert">{browseError}</p>}
            <div className="picker-list">
              {browseBusy ? <p className="muted browser-message">Loading mapped directory...</p> : directoryEntries.length ? directoryEntries.map((entry) => (
                <div className="file-row" key={entry.path}>
                  <Folder size={18} className="folder-icon" />
                  <button type="button" className="entry-name folder-link" disabled={browseBusy} onClick={() => void browseTo(entry.path)}>{entry.name}</button>
                  <span className="entry-size">Folder</span>
                </div>
              )) : <p className="muted browser-message">No subfolders found here. You can choose the current folder.</p>}
            </div>
            {browseResult && (browseOffset > 0 || browseResult.has_more) && <div className="picker-toolbar">
              <span className="muted">Showing {browseOffset + 1}-{browseOffset + browseResult.entries.length} of {browseResult.total}</span>
              <button type="button" className="secondary-button" disabled={browseOffset === 0 || browseBusy} onClick={() => void browseTo(browsePath, Math.max(0, browseOffset - 200))}>Previous</button>
              <button type="button" className="secondary-button" disabled={!browseResult.has_more || browseBusy} onClick={() => void browseTo(browsePath, browseOffset + 200)}>Next</button>
            </div>}
            <footer className="modal-footer picker-footer">
              <span>Destination: {browsePath === "." ? "Comics root" : browsePath}</span>
              {rows.filter((row) => row.path !== pickerForPath && row.series?.trim() && row.series.trim().toLocaleLowerCase() === rows.find((item) => item.path === pickerForPath)?.series?.trim().toLocaleLowerCase()).length > 0 && (
                <label className="move-apply-series-option">
                  <input type="checkbox" checked={applyToAllInSeries} onChange={(event) => setApplyToAllInSeries(event.target.checked)} />
                  Apply to all selected comics in this series
                </label>
              )}
              <button type="button" className="primary-button" disabled={browseBusy} onClick={chooseCurrentFolder}>Use this folder</button>
            </footer>
          </section>
        </div>
      )}
    </div>
  );
}
