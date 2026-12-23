import { useMemo, useState } from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, Circle, LoaderCircle, MinusCircle, X, XCircle } from "lucide-react";
import {
  selectIssueCandidate,
  selectSeriesCandidate,
  selectSeriesFromCrossVolumeIssues,
} from "./shared/identificationMatching";
import { buildProductNotes, normalizeProductNotes, replaceGeneratedProductNotes } from "./shared/productProvenance";
import { fetchComicVineIssueMetadata, loadComicVineIssues, searchComicVineSeries } from "./shared/comicVineApi";

type RunMode = "normal" | "dry-run";
type RunStatus = "Queued" | "Identifying" | "Saved" | "Changes" | "Unchanged" | "Unmatched" | "Failed";
type RunStage = "series" | "issues" | "metadata";

type AutoRunFile = {
  path: string;
  inspection: any;
  startingMetadata?: Record<string, any>;
  startingSeriesYear?: string | null;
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

type Props = {
  files: AutoRunFile[];
  productName: string;
  appVersion: string;
  schemaVersion: string;
  onClose: () => void;
  onStatusChange: (path: string, status: RunStatus) => void;
  onSaved: (originalPath: string, inspection: any, savedPath: string) => void;
  onRemoveFromSelection: (paths: string[]) => void;
};

async function postJson<T = any>(endpoint: string, body: Record<string, unknown>): Promise<T> {
  const response = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Request failed.");
  return payload as T;
}

function filename(path: string) {
  return path.split(/[\\/]/).pop() ?? path;
}


function comparableValue(value: unknown) {
  return String(value ?? "").trim();
}

function buildProposedMetadata(
  existing: Record<string, any>,
  volume: any,
  issue: any,
  enriched: Record<string, any>,
  productName: string,
  appVersion: string,
  schemaVersion: string,
) {
  const publisher = volume.publisher?.name ?? volume.publisher;
  const fallback: Record<string, string> = {};
  const fields: Record<string, unknown> = {
    ...(existing.series ? {} : { series: volume.name }),
    issue_number: issue.issue_number,
    title: issue.name,
    publisher,
    count: volume.count_of_issues,
    year: issue.cover_date?.slice(0, 4),
    summary: issue.deck ?? issue.description,
    web: issue.site_detail_url,
  };
  for (const [key, value] of Object.entries(fields)) {
    if (value !== null && value !== undefined && String(value).trim()) fallback[key] = String(value).trim();
  }
  const metadata: Record<string, string> = {};
  for (const [key, value] of Object.entries({ ...fallback, ...enriched })) {
    if (value !== null && value !== undefined && String(value).trim()) metadata[key] = String(value).trim();
  }

  const provenance = buildProductNotes(productName, Number(issue.id), Number(volume.id), appVersion, schemaVersion);
  metadata.notes = replaceGeneratedProductNotes(String(existing.notes ?? ""), productName, provenance);
  return metadata;
}

function compareMetadata(
  existing: Record<string, any>,
  proposed: Record<string, string>,
  productName: string,
  currentSeriesYear: unknown,
  proposedSeriesYear: unknown,
) {
  const updates: Record<string, unknown> = {};
  for (const [field, value] of Object.entries(proposed)) {
    const before = field === "notes" ? normalizeProductNotes(existing[field], productName) : comparableValue(existing[field]);
    const after = field === "notes" ? normalizeProductNotes(value, productName) : comparableValue(value);
    if (before !== after) updates[field] = value;
  }
  const beforeYear = comparableValue(currentSeriesYear);
  const afterYear = comparableValue(proposedSeriesYear);
  return { updates, seriesYearChanged: Boolean(afterYear) && beforeYear !== afterYear, seriesYear: afterYear || null };
}

export default function AutoRunModal({
  files,
  productName,
  appVersion,
  schemaVersion,
  onClose,
  onStatusChange,
  onSaved,
  onRemoveFromSelection,
}: Props) {
  const [mode, setMode] = useState<RunMode>("normal");
  const [running, setRunning] = useState(false);
  const [started, setStarted] = useState(false);
  const [completed, setCompleted] = useState(0);
  const [activePath, setActivePath] = useState<string | null>(null);
  const [stage, setStage] = useState<RunStage>("series");
  const [activity, setActivity] = useState<string[]>([]);
  const [statuses, setStatuses] = useState<Record<string, RunStatus>>({});
  const [error, setError] = useState<string | null>(null);
  const [removeCompletedFromSelection, setRemoveCompletedFromSelection] = useState(false);
  const [pathsToRemove, setPathsToRemove] = useState<string[]>([]);

  const counts = useMemo(() => {
    const values = Object.values(statuses);
    return {
      saved: values.filter((value) => value === "Saved").length,
      changes: values.filter((value) => value === "Changes").length,
      unchanged: values.filter((value) => value === "Unchanged").length,
      unmatched: values.filter((value) => value === "Unmatched").length,
      failed: values.filter((value) => value === "Failed").length,
    };
  }, [statuses]);

  function log(message: string) {
    setActivity((current) => [...current, new Date().toLocaleTimeString() + "  " + message]);
  }

  function updateStatus(path: string, status: RunStatus) {
    setStatuses((current) => ({ ...current, [path]: status }));
    onStatusChange(path, status);
  }

  async function identifyFile(file: AutoRunFile): Promise<RunStatus> {
    const baselineMetadata = file.inspection.metadata ?? {};
    const existing = file.startingMetadata ?? baselineMetadata;
    const baseName = filename(file.path).replace(/\.(cbz|cbr)$/i, "");
    const query = String(existing.series ?? "").trim() || baseName;
    const rawIssueNumber = String(existing.issue_number ?? "").trim();
    const collectedRange = /^\d+(?:\.\d+)?\s*-\s*\d+(?:\.\d+)?$/.test(rawIssueNumber);
    const issueNumber = collectedRange ? "" : rawIssueNumber;
    const issueYear = String(existing.year ?? "").trim();
    const seriesYear = file.startingSeriesYear ?? existing.series_year ?? null;

    setStage("series");
    log("Searching ComicVine for series: " + query);
    const searchPayload = await searchComicVineSeries({
      query,
      publisher: existing.publisher ?? null,
      year: existing.year ?? null,
      series_year: seriesYear,
      title: existing.title ?? null,
      writer: existing.writer ?? null,
      format: existing.format ?? null,
      notes: existing.notes ?? null,
      comic_path: file.path,
      issue_number: issueNumber || null,
      force_search: false,
      use_filename_parser: false,
      max_pages: 5,
    });
    const seriesCandidates = Array.isArray(searchPayload.candidates) ? searchPayload.candidates : [];
    if (searchPayload.warnings?.length) searchPayload.warnings.forEach((warning: string) => log("Warning: " + warning));
    if (!seriesCandidates.length) {
      log("No ComicVine series candidates were returned.");
      return "Unmatched";
    }

    const selection = selectSeriesCandidate(seriesCandidates, searchPayload);
    let volume = selection.candidate?.volume ?? null;
    if (volume) {
      log("Selected series " + volume.name + " using " + selection.reason + ".");
    } else if (issueNumber && issueYear) {
      const possibleVolumes = seriesCandidates.filter((candidate: any) => {
        const title = candidate.evidence?.find((item: any) => item.code === "series_title");
        const publisherConflict = candidate.evidence?.some((item: any) =>
          item.code === "publisher" && item.status === "conflict"
        );
        return title && ["exact", "close"].includes(title.status) && !publisherConflict;
      }).slice(0, 20);
      if (possibleVolumes.length) {
        log("Series ranking is ambiguous. Checking the issue and cover across " + possibleVolumes.length + " likely series runs.");
        const crossPayload = await loadComicVineIssues({
          volume_ids: possibleVolumes.map((candidate: any) => Number(candidate.volume.id)),
          issue_number: issueNumber,
          year: issueYear,
          collected_issue_range: collectedRange ? existing.issue_number ?? null : null,
          comic_path: file.path,
          limit: 100,
          max_pages: 5,
        });
        const crossCandidates = Array.isArray(crossPayload.candidates) ? crossPayload.candidates : [];
        const crossSelection = selectSeriesFromCrossVolumeIssues(
          possibleVolumes, crossCandidates, issueNumber, issueYear,
        );
        if (crossSelection) {
          volume = crossSelection.volume;
          log("Selected " + volume.name + " using cross-series issue and cover evidence.");
        }
      }
    }
    if (!volume) {
      log("Series match is ambiguous or lacks sufficient evidence. No changes were made.");
      return "Unmatched";
    }

    setStage("issues");
    log("Loading the complete issue list for " + volume.name + ".");
    const preferredSavedIssueId = searchPayload.saved_id_verification?.verified
      && searchPayload.saved_issue_resolution?.issue?.id
      && Number(searchPayload.saved_issue_resolution?.volume?.id ?? searchPayload.saved_issue_resolution?.issue?.volume?.id) === Number(volume.id)
      ? Number(searchPayload.saved_issue_resolution.issue.id)
      : null;
    const issuePayload = await loadComicVineIssues({
      volume_id: Number(volume.id),
      issue_number: issueNumber || null,
      collected_issue_range: collectedRange ? existing.issue_number ?? null : null,
      comic_path: file.path,
      limit: 100,
      max_pages: 100,
    });
    const issueCandidates = Array.isArray(issuePayload.candidates) ? issuePayload.candidates : [];
    if (issuePayload.pagination_complete === false) log("ComicVine reached its result limit before the full issue list was retrieved.");
    log("Loaded " + issueCandidates.length + " verified issue record(s).");
    const selectedCandidate = selectIssueCandidate(
      issueCandidates, issueNumber, preferredSavedIssueId, collectedRange,
    );
    if (!selectedCandidate?.issue) {
      log("No single issue has sufficiently strong saved-ID, collection, cover, or issue-number evidence. No changes were made.");
      return "Unmatched";
    }
    const issue = selectedCandidate.issue;
    log("Selected issue #" + (issue.issue_number ?? "?") + " (" + issue.id + ").");

    setStage("metadata");
    log("Retrieving full issue metadata and creator credits.");
    let enriched: Record<string, any> = {};
    try {
      const metadataPayload = await fetchComicVineIssueMetadata({
        issue_id: Number(issue.id),
        existing_metadata: existing,
      });
      enriched = metadataPayload.metadata ?? {};
    } catch (reason) {
      log("Creator enrichment was unavailable. Continuing with the verified issue's available metadata: "
        + (reason instanceof Error ? reason.message : "Unknown error."));
    }

    const proposed = buildProposedMetadata(
      existing, volume, issue, enriched, productName, appVersion, schemaVersion,
    );
    const comparison = compareMetadata(
      baselineMetadata,
      proposed,
      productName,
      baselineMetadata.series_year ?? null,
      seriesYear ?? volume.start_year ?? baselineMetadata.series_year ?? null,
    );
    const hasChanges = Object.keys(comparison.updates).length > 0;
    if (!hasChanges) {
      log("No meaningful metadata differences were found. The archive was left untouched.");
      return "Unchanged";
    }
    log("Found " + Object.keys(comparison.updates).length
      + (comparison.seriesYearChanged ? " metadata field change(s) plus a series year update." : " metadata field change(s)."));
    if (mode === "dry-run") {
      log("Dry Run: changes identified, no archive writes were performed.");
      return "Changes";
    }

    log("Saving metadata to the comic archive.");
    const savePayload = await postJson("/api/comics/save-metadata", {
      path: file.path,
      updates: comparison.updates,
      series_year: comparison.seriesYear,
    });
    if (!savePayload.inspection) throw new Error("Save completed without returning the updated inspection.");
    const savedPath = String(savePayload.path ?? file.path);
    onSaved(file.path, savePayload.inspection, savedPath);
    if (removeCompletedFromSelection) {
      setPathsToRemove((current) => [...new Set([...current, savedPath])]);
    }
    if (savedPath !== file.path) onStatusChange(savedPath, "Saved");
    log("Metadata saved and archive verification completed.");
    return "Saved";
  }

  async function startRun() {
    if (running || started || !files.length) return;
    setStarted(true);
    setRunning(true);
    setError(null);
    setCompleted(0);
    setActivity([]);
    const initial: Record<string, RunStatus> = {};
    files.forEach((file) => { initial[file.path] = "Queued"; onStatusChange(file.path, "Queued"); });
    setStatuses(initial);
    try {
      for (const [index, file] of files.entries()) {
        setActivity([]);
        setActivePath(file.path);
        setStage("series");
        updateStatus(file.path, "Identifying");
        log("Starting " + filename(file.path) + " (" + (index + 1) + " of " + files.length + ").");
        let status: RunStatus;
        try {
          status = await identifyFile(file);
        } catch (reason) {
          status = "Failed";
          log("Failed: " + (reason instanceof Error ? reason.message : "Unexpected identification error."));
        }
        updateStatus(file.path, status);
        if (removeCompletedFromSelection && status === "Unchanged") {
          setPathsToRemove((current) => [...new Set([...current, file.path])]);
        }
        log(filename(file.path) + ": " + status + ".");
        setCompleted(index + 1);
      }
      setActivePath(null);
      log("Auto Run completed.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Auto Run could not be completed.");
    } finally {
      setRunning(false);
    }
  }

  const progress = files.length ? Math.round((completed / files.length) * 100) : 0;

  return (
    <div className="modal-backdrop auto-run-backdrop" role="presentation">
      <section className="detail-modal auto-run-modal" role="dialog" aria-modal="true" aria-labelledby="auto-run-title">
        <header className="modal-header">
          <div>
            <p className="eyebrow">BATCH PROCESSING</p>
            <h2 id="auto-run-title">Auto Run</h2>
            <p className="modal-subtitle">{mode === "dry-run" ? "Dry Run, identify changes without writing to archives." : "Normal Run, identify and save meaningful metadata changes."}</p>
          </div>
          <button className="icon-button" aria-label="Close Auto Run" disabled={running} onClick={() => { if (pathsToRemove.length) onRemoveFromSelection(pathsToRemove); onClose(); }}><X size={19} /></button>
        </header>

        <div className="auto-run-mode-row">
          <span>Run mode</span>
          <div className="auto-run-mode-switch">
            <button type="button" className={mode === "normal" ? "active" : ""} disabled={started} onClick={() => setMode("normal")}>Normal Run</button>
            <button type="button" className={mode === "dry-run" ? "active" : ""} disabled={started} onClick={() => setMode("dry-run")}>Dry Run</button>
          </div>
          {!started && <p>{files.length} selected comic(s) will be processed sequentially.</p>}
          {!started && <label className="auto-run-cleanup-option"><input type="checkbox" checked={removeCompletedFromSelection} onChange={(event) => setRemoveCompletedFromSelection(event.target.checked)} /> Remove Saved and Unchanged comics from the selected list when closing</label>}
        </div>

        {started && <div className="auto-run-overall-progress">
          <div><strong>{running ? "Processing comics" : "Run complete"}</strong><span>{completed} of {files.length} completed · {progress}%</span></div>
          <div className="auto-run-progress-track" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress}><span style={{ width: progress + "%" }} /></div>
        </div>}

        <div className="auto-run-columns">
          <section className="auto-run-file-column" aria-label="Selected comics">
            <div className="auto-run-section-heading"><strong>Selected files</strong><span>{files.length}</span></div>
            <div className="auto-run-file-list">
              {files.map((file, index) => {
                const status = statuses[file.path] ?? "Queued";
                const active = activePath === file.path;
                return <div className={"auto-run-file-row" + (active ? " active" : "")} key={file.path}>
                  <StatusIcon status={status} />
                  <div><strong title={filename(file.path)}>{filename(file.path)}</strong><span className={"auto-run-file-status " + status.toLowerCase().replace(/\s+/g, "-")}>{status}</span></div>
                  {active && <small>{index + 1}/{files.length}</small>}
                </div>;
              })}
            </div>
            {started && !running && <div className="auto-run-summary">
              {mode === "normal" && <span><StatusIcon status="Saved" /><strong>{counts.saved}</strong> Saved</span>}
              {mode === "dry-run" && <span><StatusIcon status="Changes" /><strong>{counts.changes}</strong> Changes</span>}
              <span><StatusIcon status="Unchanged" /><strong>{counts.unchanged}</strong> Unchanged</span>
              <span><StatusIcon status="Unmatched" /><strong>{counts.unmatched}</strong> Unmatched</span>
              <span><StatusIcon status="Failed" /><strong>{counts.failed}</strong> Failed</span>
            </div>}
          </section>

          <section className="auto-run-activity-column" aria-label="Current comic activity">
            <div className="auto-run-section-heading"><strong>{activePath ? filename(activePath) : started ? "Activity" : "Identification activity"}</strong><span>{running ? "Working" : started ? "Complete" : "Ready"}</span></div>
            <div className="auto-run-stage-list">
              <div className={stage === "series" ? (running ? "active" : "") : "complete"}><span>1</span><strong>Series</strong></div>
              <div className={stage === "issues" ? (running ? "active" : "") : stage === "metadata" ? "complete" : ""}><span>2</span><strong>Issues</strong></div>
              <div className={stage === "metadata" && running ? "active" : ""}><span>3</span><strong>Compare and save</strong></div>
            </div>
            <div className="auto-run-log" role="log" aria-live="polite">
              {activity.length ? activity.map((line, index) => <p key={index}>{line}</p>) : <p className="muted">Start Auto Run to see the identification activity for each comic.</p>}
            </div>
            {error && <p className="error-message" role="alert">{error}</p>}
          </section>
        </div>

        <footer className="modal-footer auto-run-footer">
          <span>{running ? "Each comic is completed before the next one starts." : started ? "All selected comics have been processed." : "Archives are only written when meaningful metadata changes are found."}</span>
          {!started ? <button className="primary-button" onClick={() => void startRun()} disabled={!files.length}>Start Auto Run</button>
            : <button className="secondary-button" onClick={() => { if (pathsToRemove.length) onRemoveFromSelection(pathsToRemove); onClose(); }} disabled={running}>Close</button>}
        </footer>
      </section>
    </div>
  );
}
