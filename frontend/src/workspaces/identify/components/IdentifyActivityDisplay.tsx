import type { IdentifyActivityDisplayProps } from "../types";

export default function IdentifyActivityDisplay({ comicVineRateWait, identifyBusy, identifyError, identifyLog }: IdentifyActivityDisplayProps) {
  return (
    <section className="identify-activity-display" aria-label="Identification activity">
      <header className="identify-activity-header">
        <div><p className="eyebrow">WORKFLOW EVENTS</p><h3>Activity</h3></div>
        <span className={"identify-activity-state" + (identifyBusy ? " is-working" : identifyError ? " is-error" : "")}>
          <span aria-hidden="true" />{identifyBusy ? "Working" : identifyError ? "Needs attention" : "Waiting"}
        </span>
      </header>
      {comicVineRateWait && <p className="identify-rate-limit" role="status">
        ComicVine {comicVineRateWait.resource} request limit reached. Pausing for approximately {Math.ceil(comicVineRateWait.wait_seconds)} seconds. Identification will resume automatically.
      </p>}
      {identifyError && <p className="error-message" role="alert">{identifyError}</p>}
      <div className="identify-activity-log" role="log" aria-live="polite" aria-relevant="additions text">
        {identifyLog.length > 0 ? identifyLog.map((line,index)=><p className="identify-activity-entry" key={index}>{line}</p>) :
          <p className="muted">Identification activity will appear here.</p>}
      </div>
    </section>
  );
}
