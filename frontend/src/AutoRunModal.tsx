import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { X } from "lucide-react";
import { useActivity } from "./activity/ActivityContext";
import StartButton from "./components/actions/StartButton";
import { MAX_BULK_COMIC_ITEMS } from "./shared/limits";
import { WORKSPACE_COMPONENT_REGISTRY } from "./workspaces/workspaceComponentCatalog";
import type { ComicInspection } from "./shared/comicTypes";
import type { AutoRunJobItem } from "./workspaces/autoRun/types";
import { WorkspaceRenderer } from "./workspaces/shell/WorkspaceRenderer";
import { getWorkspaceDefinition } from "./workspaces/workspaceDefinitions";

type RunMode = "normal" | "dry-run";
type RunStatus = "Queued" | "Identifying" | "Saved" | "Changes" | "Unchanged" | "Unmatched" | "Failed";
type AutoRunFile = { path: string; inspection: ComicInspection; startingMetadata?: Record<string, any>; startingSeriesYear?: string | null };
type JobItem = AutoRunJobItem;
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

const autoRunWorkspaceDefinition = getWorkspaceDefinition("auto-run");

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
  const currentFile = currentItem ? files.find((file) => file.path === currentItem.path) : undefined;
  const currentInspection = (currentItem?.result?.inspection as ComicInspection | undefined) ?? currentFile?.inspection ?? null;
  const fileName = currentItem?.path.split(/[\\/]/).pop() ?? "";
  const activitySignals = activity.map((line) => line.toLowerCase());
  const currentStageSignal = [...activitySignals].reverse().find((line) => !line.includes("previous comic")
    && /(series|issue|cover|compare|saving metadata|writing metadata)/.test(line)) ?? "";
  const issuesStarted = /issue|cover evidence/.test(currentStageSignal);
  const compareSaveStarted = /compare\s*(?:&|and)\s*save|comparing metadata|saving metadata|writing metadata|metadata save/.test(currentStageSignal);
  const seriesMatched = activitySignals.some((line) => /series.*matched|matched.*series/.test(line))
    || issuesStarted || compareSaveStarted;
  const currentStageLabel = !started ? "Ready to start" : compareSaveStarted ? "Comparing and saving" : issuesStarted ? "Checking issues" : "Matching series";
  const seriesStageStatus = !started ? "Pending" : seriesMatched || issuesStarted || compareSaveStarted ? "Done" : "In Progress";
  const issuesStageStatus = !started ? "Pending" : compareSaveStarted ? "Done" : issuesStarted ? "In Progress" : "Pending";
  const compareSaveStageStatus = !started ? "Pending" : compareSaveStarted ? "In Progress" : "Pending";
  const isComplete = started && !running;
  const workspaceComponentContext = {
    fileName: started ? fileName : "",
    path: currentItem?.path ?? null,
    inspection: currentInspection,
    seriesMatched,
    currentStageLabel: isComplete ? "Complete" : currentStageLabel,
    running,
    isComplete,
    started,
    mode,
    selectedCount: started ? effectiveItems.length : files.length,
    maxItems: MAX_BULK_COMIC_ITEMS,
    loadingRecent,
    removeCompletedFromSelection,
    onModeChange: setMode,
    onRemoveCompletedChange: setRemoveCompletedFromSelection,
    seriesStageStatus: isComplete ? "Done" : seriesStageStatus,
    issuesStageStatus: isComplete ? "Done" : issuesStageStatus,
    compareSaveStageStatus: isComplete ? "Done" : compareSaveStageStatus,
    activity,
    error,
    isDryRun,
    counts,
    failedItems: effectiveItems.filter((item) => item.status === "failed"),
    retryingItemId,
    onRetry: (item: JobItem) => { void retryItem(item); },
  };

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

  const header = (
    <header className="modal-header">
      <div>
        <p className="eyebrow">BATCH PROCESSING</p>
        <h2 id="auto-run-title">Auto Run Workspace</h2>
        <p className="modal-subtitle">
          {isComplete ? "Complete" : running ? "Running" : isDryRun
            ? "Dry Run, identify changes without writing to archives."
            : "Normal Run, identify and save meaningful metadata changes."}
        </p>
      </div>
      {!running && <button className="icon-button" aria-label="Close Auto Run" onClick={onClose}><X size={19} /></button>}
    </header>
  );

  return (
    <div className={embedded ? "auto-run-embedded" : "modal-backdrop auto-run-backdrop"} role={embedded ? undefined : "presentation"}>
      <section className={"detail-modal auto-run-modal" + (embedded ? " workspace-embedded-modal" : "")} role={embedded ? "region" : "dialog"} aria-modal={embedded ? undefined : true} aria-labelledby="auto-run-title">
        <div className="auto-run-workspace-shell">
          <WorkspaceRenderer definition={autoRunWorkspaceDefinition} registry={WORKSPACE_COMPONENT_REGISTRY} componentContext={workspaceComponentContext} header={header} showPanelHeadings={false} />
        </div>
        <footer className="modal-footer auto-run-footer">
          <span>{running ? "Auto Run is processing one comic at a time. The workspace is locked until this job finishes." : started ? "Job results are saved and can be reviewed in Activity Center." : "Archives are only written when meaningful metadata changes are found."}</span>
          {!started && !embedded && <StartButton className="auto-run-start-button" onClick={startRun} disabled={!files.length || files.length > MAX_BULK_COMIC_ITEMS || loadingRecent} loadingLabel="Starting Auto Run..." />}
        </footer>
      </section>
    </div>
  );
}
