import { useEffect, useRef, useState } from "react";
import { useActivity } from "./activity/ActivityContext";
import MoveDestinationsDisplay from "./workspaces/move/components/MoveDestinationsDisplay";
import type { BrowseResult, CompletedMoveRow, MoveRow, MoveWorkspaceProps, MovedPath } from "./workspaces/move/types";

function normalizeMoveSeries(value: string | null | undefined): string {
  return (value ?? "").trim().replace(/\\s+/g, " ").toLocaleLowerCase();
}

export default function MoveWorkspace({ paths, pendingCount, onClose, onMoved, onOperationBusyChange, startRequest = 0, refreshRequest = 0, onStartAvailabilityChange, onRefreshAvailabilityChange, modal = false }: MoveWorkspaceProps) {
  const { startActivity, updateActivity, finishActivity } = useActivity();
  const [rows, setRows] = useState<MoveRow[]>([]);
  const [completedRows, setCompletedRows] = useState<CompletedMoveRow[]>([]);
  const [overrides, setOverrides] = useState<Record<string, string>>({});
  const [previewBusy, setPreviewBusy] = useState(false);
  const [moveBusy, setMoveBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmMove, setConfirmMove] = useState(false);
  const [pickerForPath, setPickerForPath] = useState<string | null>(null);
  const [applyToMatchingSeries, setApplyToMatchingSeries] = useState(false);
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
    setApplyToMatchingSeries(false);
    setBrowsePath(".");
    setBrowseResult(null);
    setBrowseOffset(0);
    setBrowseError(null);
    void browseTo(".");
  }

  function chooseCurrentFolder() {
    if (!pickerForPath) return;
    const selectedRow = rows.find((row) => row.path === pickerForPath);
    const normalizedSeries = normalizeMoveSeries(selectedRow?.series);
    const matchingPaths = applyToMatchingSeries && normalizedSeries
      ? rows.filter((row) => normalizeMoveSeries(row.series) === normalizedSeries).map((row) => row.path)
      : [pickerForPath];
    setOverrides((current) => {
      const next = { ...current };
      for (const path of matchingPaths) next[path] = browsePath;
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

  const pickerRow = rows.find((row) => row.path === pickerForPath);
  const selectedSeries = pickerRow?.series?.trim() || null;
  const matchingSeriesCount = selectedSeries
    ? rows.filter((row) => normalizeMoveSeries(row.series) === normalizeMoveSeries(selectedSeries)).length
    : 0;

  return (
    <MoveDestinationsDisplay
      paths={paths}
      pendingCount={pendingCount}
      rows={rows}
      completedRows={completedRows}
      previewBusy={previewBusy}
      moveBusy={moveBusy}
      error={error}
      readyCount={readyCount}
      unchangedCount={unchangedCount}
      confirmMove={confirmMove}
      pickerForPath={pickerForPath}
      browsePath={browsePath}
      browseResult={browseResult}
      browseOffset={browseOffset}
      browseBusy={browseBusy}
      browseError={browseError}
      applyToMatchingSeries={applyToMatchingSeries}
      matchingSeriesCount={matchingSeriesCount}
      selectedSeries={selectedSeries}
      modal={modal}
      onClose={onClose}
      onOpenFolderPicker={openFolderPicker}
      onConfirmMove={() => setConfirmMove(true)}
      onRefreshPreview={() => void refreshPreview()}
      onCancelMove={() => setConfirmMove(false)}
      onApplyMove={() => void applyMove()}
      onClosePicker={() => setPickerForPath(null)}
      onBrowseTo={(path, offset = 0) => void browseTo(path, offset)}
      onChooseCurrentFolder={chooseCurrentFolder}
      onApplyToMatchingSeriesChange={setApplyToMatchingSeries}
    />
  );
}
