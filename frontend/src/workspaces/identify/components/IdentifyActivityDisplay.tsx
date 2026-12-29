import type { IdentifyWorkspaceComponentProps } from "../types";

export default function IdentifyActivityDisplay({
  comicVineRateWait,
  identifyBusy,
  identifyError,
  identifyLog,
  activityOpen,
  setActivityOpen,
}: IdentifyWorkspaceComponentProps) {
  return (
    <section className="identify-activity" aria-label="Identification activity">
      <button className="activity-toggle" onClick={() => setActivityOpen((open) => !open)} aria-expanded={activityOpen}>
        <span className={identifyBusy ? "working-pulse" : "status-dot online"} />
        {identifyBusy ? "Working" : "Activity"}
        <small>{identifyLog.length}</small>
      </button>
      {comicVineRateWait && <p className="muted" role="status">
        ComicVine {comicVineRateWait.resource} request limit reached. Pausing for approximately {Math.ceil(comicVineRateWait.wait_seconds)} seconds. Identification will resume automatically.
      </p>}
      {activityOpen && <div className="identify-status compact-activity">
        <div className="identify-status-title">{identifyBusy ? "Searching ComicVine..." : identifyError ? "Identification needs attention" : "Search activity"}</div>
        <div className="identify-progress"><span className={identifyBusy ? "progress-indeterminate" : ""} /></div>
        <div className="identify-log" role="log" aria-live="polite">{identifyLog.map((line, index) => <p key={index}>{line}</p>)}</div>
      </div>}
      {identifyError && <p className="error-message" role="alert">{identifyError}</p>}
    </section>
  );
}
