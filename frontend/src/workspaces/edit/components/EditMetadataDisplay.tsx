import MetadataEditor from "../../../MetadataEditor";
import type { EditMetadataDisplayProps } from "../types";

export function EditMetadataDisplay({
  activeResult,
  coverPreviewRevision,
  loadedCoverPath,
  failedCoverPath,
  formatSize,
  onOpenCover,
  onCoverLoad,
  onCoverError,
  metadataEditorProps,
}: EditMetadataDisplayProps) {
  const { path, inspection } = activeResult;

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
      <div className="comic-summary-layout">
        <div className="cover-column">
          <div
            className={
              "large-cover-frame"
              + (loadedCoverPath === path ? " cover-ready" : failedCoverPath === path ? " cover-failed" : " cover-loading")
            }
            aria-busy={loadedCoverPath !== path && failedCoverPath !== path}
          >
            {loadedCoverPath !== path && (
              <div
                className="cover-loading-placeholder"
                role="status"
                aria-label={failedCoverPath === path ? "Comic cover unavailable" : "Loading comic cover"}
              >
                <svg viewBox="0 0 220 300" aria-hidden="true">
                  <rect className="placeholder-page" x="1" y="1" width="218" height="298" rx="8" />
                  <path className="placeholder-top" d="M1 9 Q1 1 9 1 H211 Q219 1 219 9 V54 H1Z" />
                  <text className="placeholder-brand" x="110" y="35" textAnchor="middle">COMICFORGE</text>
                  <path className="placeholder-panel" d="M24 76 L196 76 L184 224 L36 224Z" />
                  <path className="placeholder-book" d="M78 120 Q110 99 142 120 V185 Q110 164 78 185Z" />
                  <path className="placeholder-book-line" d="M110 119 V179" />
                  {failedCoverPath !== path && <circle className="placeholder-orbit" cx="110" cy="153" r="57" />}
                  <text className="placeholder-loading-text" x="110" y="260" textAnchor="middle">
                    {failedCoverPath === path ? "COVER UNAVAILABLE" : "LOADING COVER"}
                  </text>
                  {failedCoverPath !== path && (
                    <>
                      <rect className="placeholder-progress-track" x="54" y="273" width="112" height="4" rx="2" />
                      <rect className="placeholder-progress" x="54" y="273" width="42" height="4" rx="2" />
                    </>
                  )}
                </svg>
              </div>
            )}
            <img
              className="cover-preview large-cover"
              src={"/api/comics/cover-preview?path=" + encodeURIComponent(path) + "&v=" + coverPreviewRevision}
              alt={"Cover preview for " + path.split("/").pop()}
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
          <span>Embedded cover</span>
          <div className="cover-inspection-details" aria-label="Archive details">
            <div><span>Format</span><strong>{inspection.archive_type.toUpperCase()}</strong></div>
            <div><span>File size</span><strong>{formatSize(inspection.file_size_bytes)}</strong></div>
            <div>
              <span>Metadata source</span>
              <strong
                className={
                  inspection.metadata_schema_valid === true
                    ? "schema-status-valid"
                    : inspection.metadata_schema_valid === false
                      ? "schema-status-invalid"
                      : "schema-status-unknown"
                }
                title={
                  inspection.metadata_schema_valid === true
                    ? "Green: ComicInfo.xml validates against Comicsmith's current ComicInfo v2.0 schema."
                    : inspection.metadata_schema_valid === false
                      ? "Red: ComicInfo.xml does not validate against Comicsmith's current ComicInfo v2.0 schema."
                      : "No ComicInfo.xml is available to validate."
                }
              >
                {inspection.metadata_source ?? "No ComicInfo.xml found"}
              </strong>
            </div>
          </div>
        </div>
        <section className="comic-metadata-section" aria-label="Comic metadata editor">
          <div className="comic-metadata">
            <MetadataEditor
              key={path}
              path={path}
              archiveType={inspection.archive_type}
              metadata={inspection.metadata}
              metadataSource={inspection.metadata_source}
              filenameDerivedFields={inspection.filename_derived_fields ?? []}
              pageNames={metadataEditorProps.pageNames ?? []}
              coverEntry={inspection.cover_entry ?? null}
              {...metadataEditorProps}
            />
          </div>
        </section>
      </div>
    </>
  );
}
