import EditMetadataFields from "./EditMetadataFields";
import type { EditWorkspaceDisplayProps } from "../types";

export function EditWorkspaceDisplay({
  activeResult,
  coverPreviewRevision,
  pageNames,
  loadedCoverPath,
  failedCoverPath,
  formatSize,
  onOpenCover,
  onCoverLoad,
  onCoverError,
  metadataFieldsProps,
}: EditWorkspaceDisplayProps) {
  const { path, inspection } = activeResult;
  const metadata = inspection.metadata ?? {};
  const title = [metadata.series, metadata.issue_number ? `#${metadata.issue_number}` : null]
    .filter(Boolean).join(" ") || path.split("/").pop() || "Selected comic";
  const sourceStatus = inspection.metadata_source === "ComicInfo.xml"
    ? "Embedded metadata loaded"
    : inspection.metadata_source === "Filename"
      ? "Filename-derived suggestions"
      : "No embedded metadata";
  const identityDetails = [
    metadata.publisher,
    metadata.year,
    inspection.archive_type?.toUpperCase() ? `${inspection.archive_type.toUpperCase()} archive` : null,
  ].filter(Boolean).join(" · ");

  return (
    <>
      {inspection.repairs_applied?.length ? (
        <div className="inspection-repair-notice" role="status">
          <strong>Metadata migration completed</strong>
          <span>
            {inspection.repairs_applied.includes("legacy_metadata")
              ? "Embedded metadata was moved from its older storage container into the current ComicInfo.xml standard. The metadata was preserved."
              : "Duplicate ComicInfo.xml entries were normalized, keeping the newest embedded metadata."}
          </span>
        </div>
      ) : null}
      <div className="edit-workspace-layout">
        <aside className="edit-comic-identity" aria-label="Comic identity">
          <div className="edit-comic-summary">
            <div className={`edit-cover-frame ${loadedCoverPath === path ? "cover-ready" : failedCoverPath === path ? "cover-failed" : "cover-loading"}`}>
              {loadedCoverPath !== path && (
                <div className="cover-loading-placeholder" role="status" aria-label={failedCoverPath === path ? "Comic cover unavailable" : "Loading comic cover"}>
                  <svg viewBox="0 0 220 300" aria-hidden="true">
                    <rect className="placeholder-page" x="1" y="1" width="218" height="298" rx="8" />
                    <path className="placeholder-top" d="M1 9 Q1 1 9 1 H211 Q219 1 219 9 V54 H1Z" />
                    <text className="placeholder-brand" x="110" y="35" textAnchor="middle">COMICFORGE</text>
                    <path className="placeholder-panel" d="M24 76 L196 76 L184 224 L36 224Z" />
                    <path className="placeholder-book" d="M78 120 Q110 99 142 120 V185 Q110 164 78 185Z" />
                    <path className="placeholder-book-line" d="M110 119 V179" />
                    {failedCoverPath !== path && <circle className="placeholder-orbit" cx="110" cy="153" r="57" />}
                    <text className="placeholder-loading-text" x="110" y="260" textAnchor="middle">{failedCoverPath === path ? "COVER UNAVAILABLE" : "LOADING COVER"}</text>
                    {failedCoverPath !== path && <><rect className="placeholder-progress-track" x="54" y="273" width="112" height="4" rx="2" /><rect className="placeholder-progress" x="54" y="273" width="42" height="4" rx="2" /></>}
                  </svg>
                </div>
              )}
              <img
                className="edit-cover-image cover-preview"
                src={`/api/comics/cover-preview?path=${encodeURIComponent(path)}&v=${coverPreviewRevision}`}
                alt={`Cover preview for ${path.split("/").pop()}`}
                role="button"
                tabIndex={loadedCoverPath === path ? 0 : -1}
                aria-label="View larger cover preview"
                aria-haspopup="dialog"
                onClick={() => { if (loadedCoverPath === path) onOpenCover(); }}
                onKeyDown={(event) => {
                  if ((event.key === "Enter" || event.key === " ") && loadedCoverPath === path) {
                    event.preventDefault();
                    onOpenCover();
                  }
                }}
                onLoad={onCoverLoad}
                onError={onCoverError}
              />
            </div>
            <div className="edit-comic-info">
              <h3 className="edit-comic-title">{title}</h3>
              <p>{identityDetails || "Comic archive"}</p>
              <p className="edit-comic-source">{inspection.metadata_source ?? "No ComicInfo.xml found"}</p>
              <span className={inspection.metadata_schema_valid === false ? "edit-metadata-status invalid" : inspection.metadata_source === "ComicInfo.xml" ? "edit-metadata-status valid" : "edit-metadata-status unknown"}
                title={inspection.metadata_schema_valid === false ? "ComicInfo.xml does not validate against the current schema." : inspection.metadata_schema_valid === true ? "ComicInfo.xml validates against the current schema." : "No schema validation result is available."}>
                {sourceStatus}
              </span>
            </div>
            <div className="edit-source-legend" aria-label="Metadata value legend">
              <span><i className="existing" />Existing</span>
              <span><i className="new" />New</span>
              <span><i className="replaced" />Replaced</span>
            </div>
          </div>
          <dl className="edit-archive-details" aria-label="Archive details">
            <div><dt>Format</dt><dd>{inspection.archive_type.toUpperCase()}</dd></div>
            <div><dt>File size</dt><dd>{formatSize(inspection.file_size_bytes)}</dd></div>
            <div><dt>Cover entry</dt><dd>{inspection.cover_entry ?? "Not identified"}</dd></div>
          </dl>
        </aside>
        <section className="edit-metadata-content" aria-label="Comic metadata editor">
          
          <EditMetadataFields
            key={path}
            path={path}
            archiveType={inspection.archive_type}
            metadata={inspection.metadata}
            metadataSource={inspection.metadata_source}
            filenameDerivedFields={inspection.filename_derived_fields ?? []}
            pageNames={pageNames}
            coverEntry={inspection.cover_entry ?? null}
            {...metadataFieldsProps}
          />
        </section>
      </div>
    </>
  );
}
