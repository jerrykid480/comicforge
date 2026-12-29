import type { IdentifyCurrentComicDisplayProps } from "../types";

export default function IdentifyCurrentComicDisplay({
  activeResult,
  coverPreviewRevision,
  issueSearchNumber,
}: IdentifyCurrentComicDisplayProps) {
  const metadata = activeResult?.inspection?.metadata ?? {};
  return (
    <div className="identify-current-comic">
      <div className="identify-context-strip">
        <img
          src={activeResult ? "/api/comics/cover-preview?path=" + encodeURIComponent(activeResult.path) + "&v=" + coverPreviewRevision : ""}
          alt="Local comic cover"
        />
        <div>
          <span>IDENTIFYING LOCAL COMIC</span>
          <strong>{activeResult?.path.split("/").pop() ?? "No comic selected"}</strong>
          <small>{String(metadata.series ?? "Series not tagged")} · #{String(metadata.issue_number ?? issueSearchNumber ?? "?")}</small>
        </div>
      </div>
    </div>
  );
}
