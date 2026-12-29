import { AlertCircle, AlertTriangle, CheckCircle2, Circle, LoaderCircle, MinusCircle, XCircle } from "lucide-react";
import type { AutoRunJobItem, AutoRunResultCounts } from "../types";
type RunStatus = "Queued" | "Identifying" | "Saved" | "Changes" | "Unchanged" | "Unmatched" | "Failed";
export interface ActivityDisplayProps {
  readonly fileName: string;
  readonly activity: readonly string[];
  readonly error: string | null;
  readonly started: boolean;
  readonly running: boolean;
  readonly isDryRun: boolean;
  readonly counts: AutoRunResultCounts;
  readonly failedItems: readonly AutoRunJobItem[];
  readonly retryingItemId: number | null;
  readonly onRetry: (item: AutoRunJobItem) => void;
}
function isJobItem(value: unknown): value is AutoRunJobItem {
  if (!value || typeof value !== "object") return false;
  const item = value as Record<string, unknown>;
  return typeof item.id === "number" && typeof item.path === "string" && typeof item.status === "string"
    && (item.error === undefined || item.error === null || typeof item.error === "string");
}
function isCounts(value: unknown): value is AutoRunResultCounts {
  if (!value || typeof value !== "object") return false;
  const counts = value as Record<string, unknown>;
  return ["saved", "changes", "unchanged", "unmatched", "failed"].every((key) => typeof counts[key] === "number");
}
export function isActivityDisplayProps(value: unknown): value is ActivityDisplayProps {
  if (!value || typeof value !== "object") return false;
  const p = value as Record<string, unknown>;
  return typeof p.fileName === "string" && Array.isArray(p.activity) && p.activity.every((line) => typeof line === "string")
    && (typeof p.error === "string" || p.error === null) && typeof p.started === "boolean" && typeof p.running === "boolean"
    && typeof p.isDryRun === "boolean" && isCounts(p.counts) && Array.isArray(p.failedItems) && p.failedItems.every(isJobItem)
    && (typeof p.retryingItemId === "number" || p.retryingItemId === null) && typeof p.onRetry === "function";
}
function StatusIcon({ status }: { status: RunStatus }) {
  if (status === "Saved") return <CheckCircle2 size={15} className="auto-run-status-icon saved" aria-label="Saved" />;
  if (status === "Changes") return <AlertCircle size={15} className="auto-run-status-icon changes" aria-label="Changes" />;
  if (status === "Unchanged") return <MinusCircle size={15} className="auto-run-status-icon unchanged" aria-label="Unchanged" />;
  if (status === "Unmatched") return <AlertTriangle size={15} className="auto-run-status-icon unmatched" aria-label="Unmatched" />;
  if (status === "Failed") return <XCircle size={15} className="auto-run-status-icon failed" aria-label="Failed" />;
  if (status === "Identifying") return <LoaderCircle size={15} className="auto-run-spinner" aria-label="Identifying" />;
  return <Circle size={15} className="auto-run-status-icon queued" aria-label="Queued" />;
}
export default function ActivityDisplay({ fileName, activity, error, started, running, isDryRun, counts, failedItems, retryingItemId, onRetry }: ActivityDisplayProps) {
  return (
    <section className="auto-run-running-activity auto-run-activity-column" aria-label="Identification activity">
      <div className="workspace-panel-heading auto-run-section-heading">
        <h3>Current Comic Activity</h3><span>{running ? "Working" : started ? "Complete" : "Ready"}</span>
      </div>
      <div className="auto-run-activity-summary">
        <strong>{fileName || (started ? "No comic currently active" : "Activity will appear here")}</strong>
        <span>Latest events for the comic currently being processed.</span>
      </div>
      <div className="auto-run-log" role="log" aria-live="polite">
        {activity.length ? activity.map((line, index) => <p className="auto-run-activity-entry" key={index}>{line}</p>)
          : <p className="muted">{running ? "Waiting for identification activity..." : started ? "Progress details are saved as each comic completes." : "Start Auto Run to see the identification activity for each comic."}</p>}
      </div>
      {error && <p className="error-message" role="alert">{error}</p>}
      <p className="auto-run-activity-footnote">Overall Auto Run progress and job totals are shown in the Activity Center.</p>
      {started && !running && (
        <div className="auto-run-summary">
          {isDryRun ? <span><StatusIcon status="Changes" /><strong>{counts.changes}</strong> Changes</span> : <span><StatusIcon status="Saved" /><strong>{counts.saved}</strong> Saved</span>}
          <span><StatusIcon status="Unchanged" /><strong>{counts.unchanged}</strong> Unchanged</span>
          <span><StatusIcon status="Unmatched" /><strong>{counts.unmatched}</strong> Unmatched</span>
          <span><StatusIcon status="Failed" /><strong>{counts.failed}</strong> Failed</span>
        </div>
      )}
      {started && !running && failedItems.length > 0 && (
        <div className="auto-run-failed-list" aria-label="Failed comics">
          <strong>Failed items</strong>
          {failedItems.map((item) => {
            const name = item.path.split(/[\\/]/).pop() ?? item.path;
            return <div className="auto-run-failed-item" key={item.id}>
              <div><strong>{name}</strong><small>{item.error ?? "Processing failed."}</small></div>
              <button type="button" className="secondary-button auto-run-retry-button" disabled={retryingItemId !== null} onClick={() => onRetry(item)}>
                {retryingItemId === item.id ? "Queuing..." : "Retry"}
              </button>
            </div>;
          })}
        </div>
      )}
    </section>
  );
}
