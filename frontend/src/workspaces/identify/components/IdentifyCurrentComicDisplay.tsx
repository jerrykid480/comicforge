import type { IdentifyCurrentComicDisplayProps } from "../types";

export default function IdentifyCurrentComicDisplay({
  activeResult, coverPreviewRevision, issueSearchNumber, seriesSearchQuery, identifyBusy, identifyError,
}: IdentifyCurrentComicDisplayProps) {
  const metadata = activeResult?.inspection?.metadata ?? {};
  const filename = activeResult?.path?.replaceAll("\\", "/").split("/").pop() ?? "No comic selected";
  const coverUrl = activeResult?.path
    ? "/api/comics/cover-preview?path=" + encodeURIComponent(activeResult.path) + "&v=" + coverPreviewRevision
    : "";
  const status = identifyError ? "Needs attention" : identifyBusy ? "Searching ComicVine" : "Review candidates";
  return (
    <section className="identify-current-comic-display" aria-label="Current comic">
      <div className="identify-current-comic-card">
        {coverUrl ? <img className="identify-current-comic-cover" src={coverUrl} alt={"Cover for " + filename} /> :
          <div className="identify-current-comic-cover identify-current-comic-cover--empty" aria-hidden="true">No cover</div>}
        <div className="identify-current-comic-summary">
          <p className="eyebrow">CURRENT COMIC</p>
          <h3>{filename}</h3>
          <p className="identify-current-comic-location">{activeResult?.path ?? "Choose a comic from the file list."}</p>
          <span className={"identify-current-comic-status" + (identifyError ? " is-error" : identifyBusy ? " is-working" : "")}>
            <span aria-hidden="true" />{status}
          </span>
        </div>
      </div>
      <div className="identify-current-comic-facts" aria-label="Identification hints">
        <div className="identify-current-comic-fact"><small>Series hint</small><strong>{seriesSearchQuery || metadata.series || "Not detected"}</strong></div>
        <div className="identify-current-comic-fact"><small>Issue hint</small><strong>{issueSearchNumber || metadata.issue_number || "Not detected"}</strong></div>
        <div className="identify-current-comic-fact"><small>Publisher</small><strong>{metadata.publisher || "Not available"}</strong></div>
        <div className="identify-current-comic-fact"><small>Embedded series</small><strong>{metadata.series || "Not tagged"}</strong></div>
      </div>
      {identifyError && <p className="error-message" role="alert">{identifyError}</p>}
    </section>
  );
}
