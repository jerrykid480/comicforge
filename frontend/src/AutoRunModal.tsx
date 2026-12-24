import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, Circle, LoaderCircle, MinusCircle, X, XCircle } from "lucide-react";
import { useActivity } from "./activity/ActivityContext";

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

export default function AutoRunModal({ open, embedded = false, files, onClose, onRestoreFiles, onStatusChange, onSaved, onRemoveFromSelection, onRunningChange, onJobCompleted }: Props) {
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
  const [recentJobs, setRecentJobs] = useState<any[]>([]);
  const [showAllRecentJobs, setShowAllRecentJobs] = useState(false);
  const [retryingItemId, setRetryingItemId] = useState<number | null>(null);
  const handledSaved = useRef<Set<number>>(new Set());
  const handledRemoval = useRef<Set<number>>(new Set());
  const handledCompletions = useRef<Set<string>>(new Set());
  const onJobCompletedRef = useRef(onJobCompleted);
  onJobCompletedRef.current = onJobCompleted;
  const lastEventId = useRef(0);
  const checkedJobsRef = useRef(false);
  const onRestoreFilesRef = useRef(onRestoreFiles);
  const onStatusChangeRef = useRef(onStatusChange);
  const onSavedRef = useRef(onSaved);
  const onRemoveFromSelectionRef = useRef(onRemoveFromSelection);
  onRestoreFilesRef.current = onRestoreFiles;
  onStatusChangeRef.current = onStatusChange;
  onSavedRef.current = onSaved;
  onRemoveFromSelectionRef.current = onRemoveFromSelection;

  const syncJob = useCallback(async (id: string) => {
    const payload = await requestJson<{ job: any; items: JobItem[] }>(`/api/jobs/${encodeURIComponent(id)}`);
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
        setRecentJobs(payload.jobs.filter((job) => !["queued", "running"].includes(job.status)));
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
    const poll = async () => {
      try {
        const payload = await requestJson<{ job: any; items: JobItem[] }>(`/api/jobs/${encodeURIComponent(jobId)}`);
        if (cancelled) return;
        const eventPayload = await requestJson<{ events: Array<{ id: number; event_type: string; payload: { item_id?: number; message?: string } }> }>(
          `/api/jobs/${encodeURIComponent(jobId)}/events?after_id=${lastEventId.current}`
        );
        if (cancelled) return;
        if (eventPayload.events.length) {
          const liveLines: string[] = [];
          let resetActivity = false;
          for (const event of eventPayload.events) {
            lastEventId.current = Math.max(lastEventId.current, event.id);
            if (event.event_type === "item_started") {
              liveLines.length = 0;
              resetActivity = true;
            }
            if (event.event_type === "item_activity" && event.payload.message) liveLines.push(event.payload.message);
          }
          if (resetActivity) setActivity(liveLines.slice(-80));
          else if (liveLines.length) setActivity((current) => [...current, ...liveLines].slice(-80));
        }
        setJobItems(payload.items);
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
        const isActive = ["queued", "running"].includes(payload.job.status);
        if (!isActive && !handledCompletions.current.has(String(payload.job.id))) {
          handledCompletions.current.add(String(payload.job.id));
          onJobCompletedRef.current(String(payload.job.id));
        }
        setRunning(isActive);
        onRunningChange(isActive);
        if (!isActive) setError(payload.job.error ?? null);
      } catch (reason) {
        if (!cancelled) setError(reason instanceof Error ? reason.message : "Could not refresh Auto Run progress.");
      }
    };
    const timer = window.setInterval(() => void poll(), 1500);
    void poll();
    return () => { cancelled = true; window.clearInterval(timer); };
  }, [jobId, started]);

  async function reviewJob(id: string) {
    try {
      setError(null);
      lastEventId.current = 0;
      setActivity([]);
      setJobId(id);
      await syncJob(id);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load the saved Auto Run results.");
    }
  }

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
    if (files.length > 10000) return;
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
      <section className={"detail-modal auto-run-modal" + (embedded ? " workspace-embedded-modal" : "")} role="dialog" aria-modal={!embedded} aria-labelledby="auto-run-title">
        <header className="modal-header">
          <div><p className="eyebrow">BATCH PROCESSING</p><h2 id="auto-run-title">Auto Run</h2>
            <p className="modal-subtitle">{isDryRun ? "Dry Run, identify changes without writing to archives." : "Normal Run, identify and save meaningful metadata changes."}</p></div>
          {!running && <button className="icon-button" aria-label="Close Auto Run" onClick={onClose}><X size={19} /></button>}
        </header>
        <div className="auto-run-mode-row">
          <span>Run mode</span>
          <div className="auto-run-mode-switch">
            <button type="button" className={mode === "normal" ? "active" : ""} disabled={started || loadingRecent} onClick={() => setMode("normal")}>Normal Run</button>
            <button type="button" className={mode === "dry-run" ? "active" : ""} disabled={started || loadingRecent} onClick={() => setMode("dry-run")}>Dry Run</button>
          </div>
          {!started && <p>{files.length} selected comic(s) will be processed sequentially.</p>}
          {!started && <label className="auto-run-cleanup-option"><input type="checkbox" checked={removeCompletedFromSelection} onChange={(event) => setRemoveCompletedFromSelection(event.target.checked)} /> Remove Saved and Unchanged comics from the selected list as they complete</label>}
          {started && <p>{running ? "Auto Run is active. Stay on this screen until the job finishes." : "This job has finished. You can close this window or review its results later."}</p>}
        </div>
        {!started && recentJobs.length > 0 && <div className="auto-run-recent-jobs">
          <div className="auto-run-section-heading">
            <strong>Auto Run History</strong>
            <span>{recentJobs.length} saved {recentJobs.length === 1 ? "run" : "runs"}</span>
          </div>
          <div style={showAllRecentJobs ? { maxHeight: 280, overflowY: "auto" } : undefined}>
            {(showAllRecentJobs ? recentJobs : recentJobs.slice(0, 3)).map((job) => <button key={job.id} type="button" className="secondary-button" onClick={() => void reviewJob(job.id)}>
              Review {new Date(job.created_at).toLocaleString()} · {job.total_items} comics · {job.status.replace(/_/g, " ")} · {job.completed_items} completed, {job.failed_items} failed
            </button>)}
          </div>
          {recentJobs.length > 3 && <button type="button" className="secondary-button" onClick={() => setShowAllRecentJobs((value) => !value)}>
            {showAllRecentJobs ? "Show fewer runs" : `Show all ${recentJobs.length} runs`}
          </button>}
        </div>}
        {started && <div className="auto-run-overall-progress">
          <div><strong>{running ? "Processing comics in background" : "Run complete"}</strong><span>{completed} of {effectiveItems.length} completed · {progress}%</span></div>
          <div className="auto-run-progress-track" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress}><span style={{ width: progress + "%" }} /></div>
        </div>}
        <div className="auto-run-columns">
          <section className="auto-run-file-column" aria-label="Selected comics">
            <div className="auto-run-section-heading"><strong>{started ? "Job files" : "Selected files"}</strong><span>{effectiveItems.length}</span></div>
            {!started && <div className="auto-run-start-row">
              <button className="primary-button" onClick={() => void startRun()} disabled={!files.length || files.length > 10000 || loadingRecent}>Start Auto Run</button>
              {files.length > 10000 && <p className="error-message" role="status">Reduce the selection to continue.</p>}
            </div>}
            <div className="auto-run-file-list">
              {effectiveItems.map((item, index) => {
                const status = statuses[index];
                const active = activeItem?.id === item.id;
                const name = item.path.split(/[\\/]/).pop() ?? item.path;
                return <div className={"auto-run-file-row" + (active ? " active" : "")} key={item.id}>
                  <StatusIcon status={status} />
                  <div><strong title={name}>{name}</strong><span className={"auto-run-file-status " + status.toLowerCase().replace(/\s+/g, "-")}>{status}</span>{item.error && <small className="auto-run-item-error" title={item.error}>{item.error}</small>}{item.status === "failed" && !running && started && <button type="button" className="secondary-button auto-run-retry-button" disabled={retryingItemId !== null} onClick={() => void retryItem(item)}>{retryingItemId === item.id ? "Queuing..." : "Retry"}</button>}</div>
                  {active && <small>{index + 1}/{effectiveItems.length}</small>}
                </div>;
              })}
            </div>
            {started && !running && <div className="auto-run-summary">
              {isDryRun ? <span><StatusIcon status="Changes" /><strong>{counts.changes}</strong> Changes</span> : <span><StatusIcon status="Saved" /><strong>{counts.saved}</strong> Saved</span>}
              <span><StatusIcon status="Unchanged" /><strong>{counts.unchanged}</strong> Unchanged</span>
              <span><StatusIcon status="Unmatched" /><strong>{counts.unmatched}</strong> Unmatched</span>
              <span><StatusIcon status="Failed" /><strong>{counts.failed}</strong> Failed</span>
            </div>}
          </section>
          <section className="auto-run-activity-column" aria-label="Current comic activity">
            <div className="auto-run-section-heading"><strong>{activeItem ? activeItem.path.split(/[\\/]/).pop() : started ? "Activity" : "Identification activity"}</strong><span>{running ? "Working" : started ? "Complete" : "Ready"}</span></div>
            <div className="auto-run-stage-list">
              <div className={running ? "active" : "complete"}><span>1</span><strong>Series</strong></div>
              <div className={running ? "" : "complete"}><span>2</span><strong>Issues</strong></div>
              <div className={running ? "" : "complete"}><span>3</span><strong>Compare and save</strong></div>
            </div>
            <div className="auto-run-log" role="log" aria-live="polite">
              {activity.length ? activity.map((line, index) => <p key={index}>{line}</p>) : <p className="muted">{started ? "Progress details are saved as each comic completes." : "Start Auto Run to see the identification activity for each comic."}</p>}
            </div>
            {error && <p className="error-message" role="alert">{error}</p>}
          </section>
        </div>
        <footer className="modal-footer auto-run-footer">
          <span>{running ? "Auto Run is processing one comic at a time. The workspace is locked until this job finishes." : started ? "Job results are saved and can be reviewed when you return." : "Archives are only written when meaningful metadata changes are found."}</span>
        </footer>
      </section>
    </div>
  );
}
