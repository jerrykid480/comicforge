import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, Circle, LoaderCircle, MinusCircle, X, XCircle } from "lucide-react";
import { useActivity } from "./activity/ActivityContext";
import StartButton from "./components/actions/StartButton";
import { MAX_BULK_COMIC_ITEMS } from "./shared/limits";

type RunMode = "normal" | "dry-run";
type RunStatus = "Queued" | "Identifying" | "Saved" | "Changes" | "Unchanged" | "Unmatched" | "Failed";
type AutoRunFile = { path: string; inspection: any; startingMetadata?: Record<string, any>; startingSeriesYear?: string | null };
type JobItem = { id: number; path: string; status: string; error?: string | null; result?: { activity?: string[]; inspection?: any; path?: string; outcome?: string } | null };
type Props = {
  open: boolean;
  embedded?: boolean;
  files: AutoRunFile[]; productName: string; appVersion: string; schemaVersion: string; onClose: () => void;
  onRestoreFiles: (paths: string[]) => Promise<void>;
  onStatusChange: (path: string, status: RunStatus) => void;
  onSaved: (originalPath: string, inspection: any, savedPath: string) => void;
  onRemoveFromSelection: (paths: string[]) => void;
  onRunningChange: (running: boolean) => void;
  onJobCompleted: (jobId: string) => void;
  startRequest?: number;
  onStartAvailabilityChange?: (disabled: boolean) => void;
};

function StatusIcon({ status }: { status: RunStatus }) {
  if (status === "Saved") return <CheckCircle2 size={15} className="auto-run-status-icon saved" aria-label="Saved" />;
  if (status === "Changes") return <AlertCircle size={15} className="auto-run-status-icon changes" aria-label="Changes" />;
  if (status === "Unchanged") return <MinusCircle size={15} className="auto-run-status-icon unchanged" aria-label="Unchanged" />;
  if (status === "Unmatched") return <AlertTriangle size={15} className="auto-run-status-icon unmatched" aria-label="Unmatched" />;
  if (status === "Failed") return <XCircle size={15} className="auto-run-status-icon failed" aria-label="Failed" />;
  if (status === "Identifying") return <LoaderCircle size={15} className="auto-run-spinner" aria-label="Identifying" />;
  return <Circle size={15} className="auto-run-status-icon queued" aria-label="Queued" />;
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "The background job request failed.");
  return payload as T;
}

function displayStatus(item: JobItem, dryRun: boolean): RunStatus {
  if (item.status === "running") return "Identifying";
  if (item.status === "saved") return "Saved";
  if (item.status === "unmatched") return "Unmatched";
  if (item.status === "failed") return "Failed";
  if (item.status === "unchanged" && dryRun && item.result?.outcome === "changes") return "Changes";
  if (item.status === "unchanged") return "Unchanged";
  return "Queued";
}

export default function AutoRunModal({ open, embedded = false, files, onClose, onRestoreFiles, onStatusChange, onSaved, onRemoveFromSelection, onRunningChange, onJobCompleted, startRequest = 0, onStartAvailabilityChange }: Props) {
  const { upsertActivity } = useActivity();
  const [mode, setMode] = useState<RunMode>("normal");
  const [started, setStarted] = useState(false);
  const [running, setRunning] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);
  const [jobItems, setJobItems] = useState<JobItem[]>([]);
  const [activity, setActivity] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [removeCompletedFromSelection, setRemoveCompletedFromSelection] = useState(false);
  const [loadingRecent, setLoadingRecent] = useState(true);
  const [retryingItemId, setRetryingItemId] = useState<number | null>(null);
  const handledSaved = useRef<Set<number>>(new Set());
  const handledRemoval = useRef<Set<number>>(new Set());
  const handledCompletions = useRef<Set<string>>(new Set());
  const onJobCompletedRef = useRef(onJobCompleted);
  onJobCompletedRef.current = onJobCompleted;
  const lastEventId = useRef(0);
  const pollInFlight = useRef(false);
  const checkedJobsRef = useRef(false);
  const lastStartRequest = useRef(startRequest);
  const onRestoreFilesRef = useRef(onRestoreFiles);
  const onStatusChangeRef = useRef(onStatusChange);
  const onSavedRef = useRef(onSaved);
  const onRemoveFromSelectionRef = useRef(onRemoveFromSelection);
  onRestoreFilesRef.current = onRestoreFiles;
  onStatusChangeRef.current = onStatusChange;
  onSavedRef.current = onSaved;
  onRemoveFromSelectionRef.current = onRemoveFromSelection;

  const syncJob = useCallback(async (id: string) => {
    const payload = await requestJson<{ job: any; items: JobItem[]; last_event_id: number }>(`/api/jobs/${encodeURIComponent(id)}`);
    lastEventId.current = payload.last_event_id;
    setJobItems(payload.items);
    try {
      await onRestoreFilesRef.current(payload.items.map((item) => item.path));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not restore the comics from the active Auto Run job.");
    }
    const dryRun = Boolean(payload.job.options?.dry_run);
    const removeCompleted = Boolean(payload.job.options?.remove_completed_from_selection);
    setMode(dryRun ? "dry-run" : "normal");
    setRemoveCompletedFromSelection(removeCompleted);
    for (const item of payload.items) {
      onStatusChangeRef.current(item.path, displayStatus(item, dryRun));
      if (item.status === "saved" && item.result?.inspection && !handledSaved.current.has(item.id)) {
        handledSaved.current.add(item.id);
        onSavedRef.current(item.path, item.result.inspection, String(item.result.path ?? item.path));
      }
      if (!dryRun && removeCompleted && ["saved", "unchanged"].includes(item.status)
          && !handledRemoval.current.has(item.id)) {
        handledRemoval.current.add(item.id);
        onRemoveFromSelectionRef.current([item.result?.path ?? item.path]);
      }
    }
    const active = payload.items.find((item) => item.status === "running");
    const latest = active ?? [...payload.items].reverse().find((item) => item.result?.activity?.length);
    setActivity(latest?.result?.activity ?? []);
    const isActive = ["queued", "running"].includes(payload.job.status);
    if (!isActive && !handledCompletions.current.has(String(payload.job.id))) {
      handledCompletions.current.add(String(payload.job.id));
      onJobCompletedRef.current(String(payload.job.id));
    }
    setRunning(isActive);
    onRunningChange(isActive);
    setStarted(true);
    if (!isActive) setError(payload.job.error ?? null);
  }, []);

  useEffect(() => {
    if (!open && checkedJobsRef.current) return;
    checkedJobsRef.current = true;
    let cancelled = false;
    (async () => {
      try {
        const payload = await requestJson<{ jobs: any[] }>("/api/jobs?limit=100");
        if (cancelled) return;
        const active = payload.jobs.find((job) => ["queued", "running"].includes(job.status));
        if (active) {
          setJobId(active.id);
          await syncJob(active.id);
        }
      } catch (reason) {
        if (!cancelled) setError(reason instanceof Error ? reason.message : "Could not check for an existing Auto Run job.");
      } finally {
        if (!cancelled) setLoadingRecent(false);
      }
    })();
    return () => { cancelled = true; };
  }, [open, syncJob]);

  useEffect(() => {
    if (!jobId || !started) return;
    let cancelled = false;
    let timer: number;
    const poll = async () => {
      if (pollInFlight.current) return;
      pollInFlight.current = true;
      try {
        const payload = await requestJson<{
          job: any;
          items: JobItem[];
          events: Array<{ id: number; event_type: string; payload: { item_id?: number; message?: string } }>;
          next_after_id: number;
          has_more: boolean;
          reset_required: boolean;
        }>(`/api/jobs/${encodeURIComponent(jobId)}/updates?after_id=${lastEventId.current}&limit=200`);
        if (cancelled) return;
        if (payload.reset_required) {
          await syncJob(jobId);
          return;
        }
        lastEventId.current = payload.next_after_id;
        if (payload.events.length) {
          const liveLines: string[] = [];
          let resetActivity = false;
          for (const event of payload.events) {
            if (event.event_type === "item_started") {
              liveLines.length = 0;
              resetActivity = true;
            }
            if (event.event_type === "item_activity" && event.payload.message) liveLines.push(event.payload.message);
          }
          if (resetActivity) setActivity(liveLines.slice(-80));
          else if (liveLines.length) setActivity((current) => [...current, ...liveLines].slice(-80));
        }
        if (payload.items.length) {
          setJobItems((current) => {
            const changedByPath = new Map(payload.items.map((item) => [item.path, item]));
            const merged = current.map((item) => changedByPath.get(item.path) ?? item);
            const existingPaths = new Set(current.map((item) => item.path));
            payload.items.forEach((item) => {
              if (!existingPaths.has(item.path)) merged.push(item);
            });
            return merged;
          });
          const dryRun = Boolean(payload.job.options?.dry_run);
          const removeCompleted = Boolean(payload.job.options?.remove_completed_from_selection);
          for (const item of payload.items) {
            onStatusChangeRef.current(item.path, displayStatus(item, dryRun));
            if (item.status === "saved" && item.result?.inspection && !handledSaved.current.has(item.id)) {
              handledSaved.current.add(item.id);
              onSavedRef.current(item.path, item.result.inspection, String(item.result.path ?? item.path));
            }
            if (!dryRun && removeCompleted && ["saved", "unchanged"].includes(item.status)
                && !handledRemoval.current.has(item.id)) {
              handledRemoval.current.add(item.id);
              onRemoveFromSelectionRef.current([item.result?.path ?? item.path]);
            }
          }
        }
        const isActive = ["queued", "running"].includes(payload.job.status);
        if (!isActive && !handledCompletions.current.has(String(payload.job.id))) {
          handledCompletions.current.add(String(payload.job.id));
          onJobCompletedRef.current(String(payload.job.id));
        }
        setRunning(isActive);
        onRunningChange(isActive);
        if (!isActive) {
          setError(payload.job.error ?? null);
          window.clearInterval(timer);
        }
        // A backlog is drained over successive bounded polls, never as one large response.
      } catch (reason) {
        if (!cancelled) setError(reason instanceof Error ? reason.message : "Could not refresh Auto Run progress.");
      } finally {
        pollInFlight.current = false;
      }
    };
    timer = window.setInterval(() => void poll(), 1500);
    void poll();
    return () => { cancelled = true; window.clearInterval(timer); };
  }, [jobId, started, syncJob]);

  async function retryItem(item: JobItem) {
    if (!jobId || running || item.status !== "failed" || retryingItemId !== null) return;
    const name = item.path.split(/[\\/]/).pop() ?? item.path;
    if (!window.confirm(
      `Retry ${name}? ComicForge will inspect the current archive and use its current metadata as the new baseline. This avoids replaying an old save over newer archive contents.`
    )) return;
    setRetryingItemId(item.id);
    setError(null);
    try {
      await requestJson<{ status: string }>(
        `/api/jobs/${encodeURIComponent(jobId)}/items/${item.id}/retry`,
        { method: "POST" }
      );
      await syncJob(jobId);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The failed comic could not be queued for retry.");
    } finally {
      setRetryingItemId(null);
    }
  }

  async function startRun() {
    if (running || started || !files.length) return;
    if (files.length > MAX_BULK_COMIC_ITEMS) {
      setError(`Auto Run supports up to ${MAX_BULK_COMIC_ITEMS} comics per job.`);
      return;
    }
    setError(null);
    setActivity([]);
    handledSaved.current.clear();
    handledRemoval.current.clear();
    try {
      const payload = await requestJson<{ job_id: string }>("/api/jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          source: "selected_files",
          options: {
            dry_run: mode === "dry-run",
            remove_completed_from_selection: removeCompletedFromSelection,
          },
          items: files.map((file) => ({
            path: file.path,
            snapshot: {
              startingMetadata: file.startingMetadata ?? file.inspection?.metadata ?? {},
              startingSeriesYear: file.startingSeriesYear ?? file.startingMetadata?.series_year ?? file.inspection?.metadata?.series_year ?? null,
            },
          })),
        }),
      });
      lastEventId.current = 0;
      setActivity([]);
      setJobId(payload.job_id);
      setStarted(true);
      setRunning(true);
      onRunningChange(true);
      setJobItems(files.map((file, index) => ({ id: -(index + 1), path: file.path, status: "pending" })));
      files.forEach((file) => onStatusChange(file.path, "Queued"));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Auto Run could not be queued.");
    }
  }

  useEffect(() => {
    if (startRequest === lastStartRequest.current) return;
    lastStartRequest.current = startRequest;
    void startRun();
  }, [startRequest]);

  useEffect(() => {
    onStartAvailabilityChange?.(!files.length || files.length > MAX_BULK_COMIC_ITEMS || loadingRecent || started || running);
  }, [files.length, loadingRecent, started, running, onStartAvailabilityChange]);

  const effectiveItems: JobItem[] = jobItems.length ? jobItems : files.map((file, index) => ({ id: -(index + 1), path: file.path, status: "pending" }));
  const isDryRun = jobItems.length ? mode === "dry-run" : mode === "dry-run";
  const statuses = effectiveItems.map((item) => displayStatus(item, isDryRun));
  const counts = useMemo(() => ({
    saved: statuses.filter((value) => value === "Saved").length,
    changes: statuses.filter((value) => value === "Changes").length,
    unchanged: statuses.filter((value) => value === "Unchanged").length,
    unmatched: statuses.filter((value) => value === "Unmatched").length,
    failed: statuses.filter((value) => value === "Failed").length,
  }), [jobItems, mode, files]);
  const completed = statuses.filter((value) => ["Saved", "Changes", "Unchanged", "Unmatched", "Failed"].includes(value)).length;
  const progress = effectiveItems.length ? Math.round(completed / effectiveItems.length * 100) : 0;
  const activeItem = effectiveItems.find((item) => item.status === "running");
  const currentItem = activeItem ?? effectiveItems.find((item) => ["queued", "pending"].includes(item.status));
  const activitySignals = activity.map((line) => line.toLowerCase());
  const currentStageSignal = [...activitySignals].reverse().find((line) => !line.includes("previous comic")
    && /(series|issue|cover|compare|saving metadata|writing metadata)/.test(line)) ?? "";
  const issuesStarted = /issue|cover evidence/.test(currentStageSignal);
  const compareSaveStarted = /compare\s*(?:&|and)\s*save|comparing metadata|saving metadata|writing metadata|metadata save/.test(currentStageSignal);
  const seriesMatched = activitySignals.some((line) => /series.*matched|matched.*series/.test(line))
    || issuesStarted || compareSaveStarted;
  const currentStageLabel = compareSaveStarted ? "Comparing and saving" : issuesStarted ? "Checking issues" : "Matching series";
  const seriesStageStatus = seriesMatched || issuesStarted || compareSaveStarted ? "Done" : "In Progress";
  const issuesStageStatus = compareSaveStarted ? "Done" : issuesStarted ? "In Progress" : "Pending";
  const compareSaveStageStatus = compareSaveStarted ? "In Progress" : "Pending";

  useEffect(() => {
    if (!jobId || !started) return;
    upsertActivity(`auto-run-${jobId}`, "Auto Run", {
      status: running ? "running" : error ? "error" : "success",
      progress,
      message: running ? `Processing comics, ${completed} of ${effectiveItems.length} completed` : `Completed ${completed} of ${effectiveItems.length} comics`,
      detail: error ?? activeItem?.path.split(/[\\/]/).pop() ?? `${completed} of ${effectiveItems.length} comics processed`,
    });
  }, [jobId, started, running, progress, completed, effectiveItems.length, activeItem?.path, error, upsertActivity]);

  if (!open) return null;

  return (
    <div className={embedded ? "auto-run-embedded" : "modal-backdrop auto-run-backdrop"} role={embedded ? undefined : "presentation"}>
      <section className={"detail-modal auto-run-modal" + (embedded ? " workspace-embedded-modal" : "")} role={embedded ? "region" : "dialog"} aria-modal={embedded ? undefined : true} aria-labelledby="auto-run-title">
        <header className="modal-header">
          <div><p className="eyebrow">BATCH PROCESSING</p><h2 id="auto-run-title">Auto Run Workspace</h2>
            <p className="modal-subtitle">{running ? "Running" : isDryRun ? "Dry Run, identify changes without writing to archives." : "Normal Run, identify and save meaningful metadata changes."}</p></div>
          {!running && <button className="icon-button" aria-label="Close Auto Run" onClick={onClose}><X size={19} /></button>}
        </header>
        {started && running ? (
          <section className="workspace-panel auto-run-running-panel" aria-label="Current comic processing">
            <div className="workspace-panel-heading auto-run-section-heading">
              <strong>Current Comic</strong>
              <span className="auto-run-running-state">Running</span>
            </div>
            <div className="auto-run-running-content">
              <section className="auto-run-current-comic" aria-label="Current comic">
                <p className="auto-run-running-eyebrow">CURRENT COMIC</p>
                <h3>{currentItem?.path.split(/[\\/]/).pop() ?? "Preparing next comic"}</h3>
                <p className="auto-run-current-match">{seriesMatched ? "Series matched" : "Matching series"}</p>
                <strong className="auto-run-current-stage">{currentStageLabel}</strong>
              </section>
              <section className="auto-run-running-stages" aria-label="Identification stages">
                <h3>Identification Stages</h3>
                <div className="auto-run-running-stage" data-stage-status={seriesStageStatus.toLowerCase().replace(" ", "-")}>
                  <strong>Series</strong><span>{seriesStageStatus}</span>
                </div>
                <div className="auto-run-running-stage" data-stage-status={issuesStageStatus.toLowerCase().replace(" ", "-")}>
                  <strong>Issues</strong><span>{issuesStageStatus}</span>
                </div>
                <div className="auto-run-running-stage" data-stage-status={compareSaveStageStatus.toLowerCase().replace(" ", "-")}>
                  <strong>Compare &amp; Save</strong><span>{compareSaveStageStatus}</span>
                </div>
              </section>
              <section className="auto-run-running-activity" aria-label="Live activity">
                <h3>Live Activity</h3>
                <div className="auto-run-log" role="log" aria-live="polite">
                  {activity.length ? activity.map((line, index) => <p key={index}>{line}</p>) : <p className="muted">Waiting for identification activity...</p>}
                </div>
              </section>
              {error && <p className="error-message" role="alert">{error}</p>}
            </div>
          </section>
        ) : (
        <div className="auto-run-columns">
          <section className="workspace-panel auto-run-config-column" aria-label="Run configuration">
            <div className="workspace-panel-heading auto-run-section-heading"><strong>Run configuration</strong><span>{started ? running ? "Running" : "Complete" : "Ready"}</span></div>
            <div className="workspace-panel-content auto-run-config-content">
              <p>Choose how ComicForge handles this batch before starting.</p>
              <div className="auto-run-mode-switch">
                <button type="button" className={mode === "normal" ? "active" : ""} disabled={started || loadingRecent} onClick={() => setMode("normal")}>Normal Run</button>
                <button type="button" className={mode === "dry-run" ? "active" : ""} disabled={started || loadingRecent} onClick={() => setMode("dry-run")}>Dry Run</button>
              </div>
              <div className="auto-run-mode-description">
                {isDryRun
                  ? "Dry Run identifies and reports proposed changes without writing to comic archives."
                  : "Normal Run identifies comics and saves meaningful metadata changes."}
              </div>
              {!started ? (
                <label className="auto-run-cleanup-option">
                  <input type="checkbox" checked={removeCompletedFromSelection} onChange={(event) => setRemoveCompletedFromSelection(event.target.checked)} disabled={loadingRecent} />
                  Remove Saved and Unchanged comics from the selected list as they complete
                </label>
              ) : (
                <p className="auto-run-config-status">
                  {running
                    ? "Auto Run is active. Comics are processed sequentially, one at a time."
                    : "This job has finished. Results remain available in Activity Center."}
                </p>
              )}
              <div className="auto-run-selection-summary">
                <strong>{started ? effectiveItems.length : files.length} selected comic(s)</strong>
                <small>Maximum 500 comics per job. Items are processed sequentially.</small>
              </div>
              {loadingRecent && <p className="muted" role="status">Checking for an active Auto Run job...</p>}
              {files.length > MAX_BULK_COMIC_ITEMS && !started && (
                <p className="error-message" role="status">Auto Run supports up to {MAX_BULK_COMIC_ITEMS} comics per job. Reduce the selection to continue.</p>
              )}
            </div>
          </section>
          <section className="workspace-panel auto-run-activity-column" aria-label="Identification activity">
            <div className="workspace-panel-heading auto-run-section-heading">
              <strong>{activeItem ? activeItem.path.split(/[\\/]/).pop() : started ? "Activity" : "Identification activity"}</strong>
              <span>{running ? "Working" : started ? "Complete" : "Ready"}</span>
            </div>
            <div className="auto-run-stage-list">
              <div className={running ? "active" : started ? "complete" : ""}><span>1</span><strong>Series</strong></div>
              <div className={started && !running ? "complete" : ""}><span>2</span><strong>Issues</strong></div>
              <div className={started && !running ? "complete" : ""}><span>3</span><strong>Compare and save</strong></div>
            </div>
            <div className="auto-run-log" role="log" aria-live="polite">
              {activity.length ? activity.map((line, index) => <p key={index}>{line}</p>) : <p className="muted">{started ? "Progress details are saved as each comic completes." : "Start Auto Run to see the identification activity for each comic."}</p>}
            </div>
            {error && <p className="error-message" role="alert">{error}</p>}
            {started && !running && (
              <div className="auto-run-summary">
                {isDryRun ? <span><StatusIcon status="Changes" /><strong>{counts.changes}</strong> Changes</span> : <span><StatusIcon status="Saved" /><strong>{counts.saved}</strong> Saved</span>}
                <span><StatusIcon status="Unchanged" /><strong>{counts.unchanged}</strong> Unchanged</span>
                <span><StatusIcon status="Unmatched" /><strong>{counts.unmatched}</strong> Unmatched</span>
                <span><StatusIcon status="Failed" /><strong>{counts.failed}</strong> Failed</span>
              </div>
            )}
            {started && !running && effectiveItems.some((item) => item.status === "failed") && (
              <div className="auto-run-failed-list" aria-label="Failed comics">
                <strong>Failed items</strong>
                {effectiveItems.filter((item) => item.status === "failed").map((item) => {
                  const name = item.path.split(/[\\/]/).pop() ?? item.path;
                  return (
                    <div className="auto-run-failed-item" key={item.id}>
                      <div><strong>{name}</strong><small>{item.error ?? "Processing failed."}</small></div>
                      <button type="button" className="secondary-button auto-run-retry-button" disabled={retryingItemId !== null} onClick={() => void retryItem(item)}>{retryingItemId === item.id ? "Queuing..." : "Retry"}</button>
                    </div>
                  );
                })}
              </div>
            )}
          </section>
        </div>
        )}
        <footer className="modal-footer auto-run-footer">
          <span>{running ? "Auto Run is processing one comic at a time. The workspace is locked until this job finishes." : started ? "Job results are saved and can be reviewed in Activity Center." : "Archives are only written when meaningful metadata changes are found."}</span>
          {!started && !embedded && <StartButton className="auto-run-start-button" onClick={startRun} disabled={!files.length || files.length > MAX_BULK_COMIC_ITEMS || loadingRecent} loadingLabel="Starting Auto Run..." />}
        </footer>
      </section>
    </div>
  );
}
