import { useState } from "react";
import type { ComicInspection } from "../../../shared/comicTypes";

export type AutoRunMode = "normal" | "dry-run";
export interface CurrentComicDisplayProps {
  readonly fileName: string;
  readonly path: string | null;
  readonly inspection: ComicInspection | null;
  readonly seriesMatched: boolean;
  readonly currentStageLabel: string;
  readonly running: boolean;
  readonly isComplete: boolean;
  readonly started: boolean;
  readonly mode: AutoRunMode;
  readonly selectedCount: number;
  readonly maxItems: number;
  readonly loadingRecent: boolean;
  readonly removeCompletedFromSelection: boolean;
  readonly onModeChange: (mode: AutoRunMode) => void;
  readonly onRemoveCompletedChange: (checked: boolean) => void;
}
export function isCurrentComicDisplayProps(value: unknown): value is CurrentComicDisplayProps {
  if (!value || typeof value !== "object") return false;
  const p = value as Record<string, unknown>;
  return typeof p.fileName === "string"
    && (typeof p.path === "string" || p.path === null)
    && (p.inspection === null || (typeof p.inspection === "object" && p.inspection !== null))
    && typeof p.seriesMatched === "boolean" && typeof p.currentStageLabel === "string"
    && typeof p.running === "boolean" && typeof p.isComplete === "boolean" && typeof p.started === "boolean"
    && (p.mode === "normal" || p.mode === "dry-run") && typeof p.selectedCount === "number"
    && typeof p.maxItems === "number" && typeof p.loadingRecent === "boolean"
    && typeof p.removeCompletedFromSelection === "boolean"
    && typeof p.onModeChange === "function" && typeof p.onRemoveCompletedChange === "function";
}
function displayValue(value: unknown, fallback: string): string {
  if (typeof value === "string" && value.trim()) return value.trim();
  if (typeof value === "number") return String(value);
  return fallback;
}
export default function CurrentComicDisplay({
  fileName, path, inspection, seriesMatched, currentStageLabel, running, isComplete, started,
  mode, selectedCount, maxItems, loadingRecent, removeCompletedFromSelection,
  onModeChange, onRemoveCompletedChange,
}: CurrentComicDisplayProps) {
  const [coverUnavailablePath, setCoverUnavailablePath] = useState<string | null>(null);
  const metadata = inspection?.metadata ?? {};
  const series = displayValue(metadata.series, "Waiting for series match");
  const issue = displayValue(metadata.issue_number ?? metadata.number, "Not identified yet");
  const publisher = displayValue(metadata.publisher, "Not available");
  const coverEntry = inspection?.cover_entry ?? null;
  const hasCover = Boolean(path && coverEntry && coverUnavailablePath !== path);
  const statusLabel = isComplete ? "Batch complete" : seriesMatched ? "Series matched" : running ? "Matching series" : "Preparing next comic";

  if (!started) {
    return (
      <section className="auto-run-config-column" aria-label="Run configuration">
        <div className="workspace-panel-heading auto-run-section-heading">
          <strong>Run configuration</strong><span>{loadingRecent ? "Checking" : "Ready"}</span>
        </div>
        <div className="auto-run-config-content">
          <p>Choose how ComicForge handles this batch before starting.</p>
          <div className="auto-run-mode-switch" role="group" aria-label="Auto Run mode">
            <button type="button" className={mode === "normal" ? "active" : ""} aria-pressed={mode === "normal"} disabled={loadingRecent} onClick={() => onModeChange("normal")}>Normal Run</button>
            <button type="button" className={mode === "dry-run" ? "active" : ""} aria-pressed={mode === "dry-run"} disabled={loadingRecent} onClick={() => onModeChange("dry-run")}>Dry Run</button>
          </div>
          <div className="auto-run-mode-description">
            {mode === "dry-run" ? "Dry Run identifies and reports proposed changes without writing to comic archives." : "Normal Run identifies comics and saves meaningful metadata changes."}
          </div>
          <label className="auto-run-cleanup-option">
            <input type="checkbox" checked={removeCompletedFromSelection} onChange={(event) => onRemoveCompletedChange(event.target.checked)} disabled={loadingRecent} />
            Remove Saved and Unchanged comics from the selected list as they complete
          </label>
          <div className="auto-run-selection-summary">
            <strong>{selectedCount} selected comic(s)</strong><small>Maximum {maxItems} comics per job. Items are processed sequentially.</small>
          </div>
          {loadingRecent && <p className="muted" role="status">Checking for an active Auto Run job...</p>}
          {selectedCount > maxItems && <p className="error-message" role="status">Auto Run supports up to {maxItems} comics per job. Reduce the selection to continue.</p>}
        </div>
      </section>
    );
  }
  return (
    <section className="auto-run-current-comic-display" aria-label="Current comic display">
      <div className="workspace-panel-heading auto-run-section-heading">
        <strong>Current Comic</strong><span className="auto-run-running-state">{running ? "Running" : "Complete"}</span>
      </div>
      <section className="auto-run-current-comic" aria-label="Current comic">
        <div className="auto-run-comic-identity">
          <div className="auto-run-cover-frame">
            {hasCover && path ? <img className="auto-run-cover-image" src={`/api/comics/cover-preview?path=${encodeURIComponent(path)}`} alt={`Cover for ${fileName}`} onError={() => setCoverUnavailablePath(path)} />
              : <div className="auto-run-cover-placeholder" aria-label="Comic cover unavailable">Cover unavailable</div>}
          </div>
          <div className="auto-run-comic-copy">
            <p className="auto-run-running-eyebrow">CURRENT COMIC</p>
            <h3>{fileName || (isComplete ? "All comics processed" : "Preparing next comic")}</h3>
            <p className="auto-run-current-match">{statusLabel}</p>
            <strong className="auto-run-current-stage">{currentStageLabel}</strong>
          </div>
        </div>
        <div className="auto-run-comic-facts" aria-label="Comic identification details">
          <div><small>Series</small><strong>{series}</strong></div>
          <div><small>Candidate issue</small><strong>{issue}</strong></div>
          <div><small>Publisher</small><strong>{publisher}</strong></div>
          <div><small>Cover entry</small><strong>{coverEntry ?? "Not identified"}</strong></div>
        </div>
      </section>
    </section>
  );
}
