import { ChevronLeft, FileArchive, Folder, RefreshCw, X } from "lucide-react";
import ConfirmDialog from "../../../ConfirmDialog";
import StartButton from "../../../components/actions/StartButton";
import type { MoveDestinationsDisplayProps } from "../types";

export default function MoveDestinationsDisplay({
  paths, pendingCount, rows, completedRows, previewBusy, moveBusy, error,
  readyCount, unchangedCount, confirmMove, pickerForPath, browsePath, browseResult,
  browseOffset, browseBusy, browseError, applyToMatchingSeries, matchingSeriesCount,
  selectedSeries, modal, onClose, onOpenFolderPicker, onConfirmMove, onRefreshPreview,
  onCancelMove, onApplyMove, onClosePicker, onBrowseTo, onChooseCurrentFolder,
  onApplyToMatchingSeriesChange,
}: MoveDestinationsDisplayProps) {
  const directoryEntries = browseResult?.entries.filter((entry) => entry.kind === "directory") ?? [];
  return (
    <div className="workspace-move-panel">
      <section className="detail-modal rename-modal workspace-embedded-modal" role={modal ? "dialog" : "region"} aria-modal={modal || undefined} aria-labelledby="move-title">
        <header className="modal-header">
          <div>
            <p className="eyebrow">FILE MANAGEMENT</p>
            <h2 id="move-title">Move Workspace</h2>
            <p className="modal-subtitle">Destinations are suggested from each comic's saved ComicInfo.xml Series value. Moving does not change metadata.</p>
          </div>
          <button type="button" className="icon-button" aria-label="Close Move workspace" disabled={moveBusy} onClick={onClose}><X size={19} /></button>
        </header>
        {pendingCount > 0 ? (
          <div className="workspace-tool-empty"><FileArchive size={28} /><strong>Save pending changes first</strong><span>Move uses the saved Series value in ComicInfo.xml. Save or reject pending metadata changes before moving these comics.</span></div>
        ) : paths.length === 0 && completedRows.length === 0 ? (
          <div className="workspace-tool-empty"><FileArchive size={28} /><strong>Select comics to move</strong><span>Choose one or more comics in the selection column, then return here.</span></div>
        ) : (
          <>
            <div className="workspace-move-content">
              {error && <p className="error-message" role="alert">{error}</p>}
              {previewBusy && <p className="muted browser-message" role="status">Refreshing destinations automatically...</p>}
              {paths.length > 0 && <div className="rename-preview-list move-preview-list">
                {rows.map((row) => (
                  <div className="rename-preview-row move-preview-row" key={row.path}>
                    <div className="move-preview-details">
                      <strong>{row.old_name || row.path.split("/").pop()}</strong>
                      <span>Series: {row.series || "No saved Series value in ComicInfo.xml"}</span>
                      <span>Destination: {row.destination || "Choose a destination folder"}</span>
                      {row.new_path && <span>Proposed path: {row.new_path}</span>}
                      {row.error && <small className="rename-conflict">{row.error}</small>}
                    </div>
                    <div className="move-row-actions">
                      <button type="button" className="secondary-button" disabled={previewBusy || moveBusy} onClick={() => onOpenFolderPicker(row.path)}>Choose folder</button>
                      <small className={row.unchanged ? "rename-unchanged" : row.ok ? "rename-ready" : "rename-conflict"}>{row.unchanged ? "Already there" : row.ok ? "Ready" : "Needs attention"}</small>
                    </div>
                  </div>
                ))}
              </div>}
              {completedRows.length > 0 && <>
                <h3 className="move-completed-heading">Completed moves</h3>
                <div className="rename-preview-list move-preview-list move-completed-list" aria-label="Completed moves">
                  {completedRows.map((row) => (
                    <div className="rename-preview-row move-preview-row" key={row.path}>
                      <div className="move-preview-details">
                        <strong>{row.old_name}</strong>
                        <span>Series: {row.series || "No saved Series value in ComicInfo.xml"}</span>
                        <span>Destination: {row.destination || "Unknown"}</span>
                        <span>Moved to: {row.new_path}</span>
                      </div>
                      <div className="move-row-actions"><small className="rename-ready">Moved</small></div>
                    </div>
                  ))}
                </div>
              </>}
            </div>
            {paths.length > 0 && <footer className="modal-footer">
              <span>{previewBusy ? "Checking destinations..." : `${readyCount} ready to move, ${unchangedCount} already there, ${rows.filter((row) => !row.ok).length} need attention`}</span>
              {modal && <>
                <button type="button" className="secondary-button" disabled={previewBusy || moveBusy || !paths.length} onClick={onRefreshPreview}>Refresh preview</button>
                <StartButton disabled={previewBusy || moveBusy || rows.length !== paths.length || rows.some((row) => !row.ok) || readyCount === 0} onClick={onConfirmMove} />
              </>}
            </footer>}
          </>
        )}
      </section>

      {confirmMove && (
        <ConfirmDialog
          title="Move selected comics?"
          description={`Move ${readyCount} comic(s) to their displayed destination folders? Existing files will not be overwritten. The original paths are restored if a later move in this operation fails.`}
          actions={[
            { label: "Cancel", variant: "secondary", onClick: onCancelMove },
            { label: "Move comics", variant: "primary", onClick: onApplyMove },
          ]}
          onClose={onCancelMove}
        />
      )}

      {pickerForPath && (
        <div className="modal-backdrop picker-backdrop move-folder-picker-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget && !browseBusy) onClosePicker(); }}>
          <section className="detail-modal picker-modal" role="dialog" aria-modal="true" aria-labelledby="move-folder-picker-title">
            <header className="modal-header">
              <div><p className="eyebrow">MAPPED COMIC DIRECTORY</p><h2 id="move-folder-picker-title">Choose destination folder</h2><p className="modal-subtitle">Choose an existing folder inside the mapped /comics directory.</p></div>
              <button type="button" className="icon-button" aria-label="Close destination folder picker" onClick={onClosePicker}><X size={19} /></button>
            </header>
            <div className="picker-location"><button type="button" disabled={browseBusy} onClick={() => onBrowseTo(".")}>Comics root</button><span>/</span><strong>{browsePath === "." ? " " : browsePath}</strong></div>
            <div className="picker-toolbar">
              <button type="button" className="secondary-button" onClick={() => browseResult?.parent && onBrowseTo(browseResult.parent)} disabled={!browseResult?.parent || browseBusy}><ChevronLeft size={15} /> Parent</button>
              <button type="button" className="secondary-button" onClick={() => onBrowseTo(browsePath)} disabled={browseBusy}><RefreshCw size={14} /> Refresh</button>
            </div>
            {browseError && <p className="error-message picker-error" role="alert">{browseError}</p>}
            <div className="picker-list">
              {browseBusy ? <p className="muted browser-message">Loading mapped directory...</p> : directoryEntries.length ? directoryEntries.map((entry) => (
                <div className="file-row" key={entry.path}>
                  <Folder size={18} className="folder-icon" />
                  <button type="button" className="entry-name folder-link" disabled={browseBusy} onClick={() => onBrowseTo(entry.path)}>{entry.name}</button>
                  <span className="entry-size">Folder</span>
                </div>
              )) : <p className="muted browser-message">No subfolders found here. You can choose the current folder.</p>}
            </div>
            {browseResult && (browseOffset > 0 || browseResult.has_more) && <div className="picker-toolbar">
              <span className="muted">Showing {browseOffset + 1}-{browseOffset + browseResult.entries.length} of {browseResult.total}</span>
              <button type="button" className="secondary-button" disabled={browseOffset === 0 || browseBusy} onClick={() => onBrowseTo(browsePath, Math.max(0, browseOffset - 200))}>Previous</button>
              <button type="button" className="secondary-button" disabled={!browseResult.has_more || browseBusy} onClick={() => onBrowseTo(browsePath, browseOffset + 200)}>Next</button>
            </div>}
            {selectedSeries && matchingSeriesCount > 1 && (
              <div className="move-apply-all-option">
                <label>
                  <input type="checkbox" checked={applyToMatchingSeries} onChange={(event) => onApplyToMatchingSeriesChange(event.target.checked)} disabled={browseBusy || moveBusy} />
                  Apply this folder to all {matchingSeriesCount} selected comics in series "{selectedSeries}"
                </label>
              </div>
            )}
            <footer className="modal-footer picker-footer">
              <span>Destination: {browsePath === "." ? "Comics root" : browsePath}</span>
              <button type="button" className="primary-button" disabled={browseBusy} onClick={onChooseCurrentFolder}>Use this folder</button>
            </footer>
          </section>
        </div>
      )}
    </div>
  );
}
