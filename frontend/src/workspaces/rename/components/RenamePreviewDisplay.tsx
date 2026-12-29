import { X } from "lucide-react";
import type { RenamePreviewDisplayProps } from "../types";

export default function RenamePreviewDisplay({
  format, issuePadding, volumePadding, settingsStatus, example, error, preview,
  filenameOverrides, busy, selectedCount, formatEditorOpen, formatInputRef,
  setFormatEditorOpen, onFormatChange, onIssuePaddingChange, onVolumePaddingChange,
  onFilenameChange, onClose,
}: RenamePreviewDisplayProps) {
  return (
    <div className="workspace-rename-panel">
      <section className="rename-workspace" role="region" aria-labelledby="rename-title">
        <header className="rename-workspace-header">
          <div>
            <p className="eyebrow">FILE MANAGEMENT</p>
            <h2 id="rename-title">Rename Workspace</h2>
            <p className="modal-subtitle">Preview new filenames before applying changes. Existing files will never be overwritten.</p>
          </div>
          <button className="icon-button" type="button" aria-label="Close rename preview" disabled={busy} onClick={onClose}>
            <X size={19} />
          </button>
        </header>
        <div className="rename-workspace-content">
          <div className="rename-workspace-controls">
            <button className="rename-format-summary" type="button" aria-label="Filename settings"
              aria-expanded={formatEditorOpen} aria-controls="rename-format-editor"
              onClick={() => setFormatEditorOpen((current) => !current)}>
              <span className="rename-format-summary-copy">
                <strong>Filename format</strong>
                <small>{format}</small>
                <small>Issue padding: {issuePadding === "0" ? "None" : issuePadding + " digits"} · Volume padding: {volumePadding === "0" ? "None" : volumePadding + " digits"}</small>
              </span>
              <span className="rename-format-chevron" aria-hidden="true">{formatEditorOpen ? "−" : "＋"}</span>
            </button>
            <div className="rename-format-editor" id="rename-format-editor" hidden={!formatEditorOpen}>
              <label className="metadata-editor-field">Format
                <input ref={formatInputRef} value={format} onChange={(event) => onFormatChange(event.target.value)} />
              </label>
              <div className="rename-padding-grid">
                <label className="metadata-editor-field">Issue number padding
                  <select value={issuePadding} onChange={(event) => onIssuePaddingChange(event.target.value)}>
                    <option value="0">None</option><option value="2">2 digits</option><option value="3">3 digits</option><option value="4">4 digits</option><option value="5">5 digits</option>
                  </select>
                </label>
                <label className="metadata-editor-field">Volume number padding
                  <select value={volumePadding} onChange={(event) => onVolumePaddingChange(event.target.value)}>
                    <option value="0">None</option><option value="2">2 digits</option><option value="3">3 digits</option><option value="4">4 digits</option><option value="5">5 digits</option>
                  </select>
                </label>
              </div>
              <p className="cache-location">Settings: {settingsStatus === "loading" ? "Loading..." : settingsStatus === "saving" ? "Saving..." : settingsStatus === "saved" ? "Saved" : "Save failed"}</p>
              <div className="rename-field-tokens" aria-label="Insert filename fields">
                <span>Insert field:</span>
                {(["series", "year", "volume", "issue", "title", "publisher"] as const).map((field) => (
                  <button key={field} type="button" className="rename-field-token" onClick={() => {
                    const input = formatInputRef.current;
                    const start = input?.selectionStart ?? format.length;
                    const end = input?.selectionEnd ?? start;
                    const token = `{${field}}`;
                    onFormatChange(format.slice(0, start) + token + format.slice(end));
                    window.requestAnimationFrame(() => {
                      if (!input) return;
                      input.focus();
                      const cursor = start + token.length;
                      input.setSelectionRange(cursor, cursor);
                    });
                  }}>{"{" + field + "}"}</button>
                ))}
              </div>
              <p className="cache-location">Live example: <strong>{example}</strong></p>
              <p className="muted">The example uses the same formatting and filename-safety rules as an actual rename.</p>
              <div className="rename-format-done">
                <button type="button" className="secondary-button" onClick={() => setFormatEditorOpen(false)}>Done</button>
              </div>
            </div>
            {error && <p className="error-message" role="alert">{error}</p>}
            {preview.length > 0 && (
              <div className="rename-preview-list" aria-label="Filename preview">
                {preview.map((item) => {
                  const generatedName = String(item.new_name ?? item.old_name ?? item.path.split("/").pop() ?? "");
                  const extension = generatedName.includes(".") ? generatedName.slice(generatedName.lastIndexOf(".")) : "";
                  const generatedStem = extension ? generatedName.slice(0, -extension.length) : generatedName;
                  const value = filenameOverrides[item.path] ?? generatedStem;
                  const oldName = item.old_name ?? item.path.split("/").pop() ?? item.path;
                  return (
                    <div className="rename-preview-row" key={item.path}>
                      <div className="rename-preview-names">
                        <strong>{oldName}</strong>
                        <label className="rename-preview-edit">
                          <input aria-label={`New filename for ${oldName}`} value={value} disabled={busy || !item.old_name}
                            onChange={(event) => onFilenameChange(item.path, event.target.value, extension)} />
                          <span className="rename-preview-extension">{extension}</span>
                        </label>
                      </div>
                      <small className={item.unchanged ? "rename-unchanged" : item.ok ? "rename-ready" : "rename-conflict"}>
                        {item.unchanged ? "Unchanged" : item.ok ? "Ready" : item.error}
                      </small>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
        <footer className="rename-workspace-footer">
          <span>{preview.length ? preview.filter((item) => item.ok && !item.unchanged).length + " ready to rename, " + preview.filter((item) => item.unchanged).length + " unchanged" : selectedCount + " selected"}</span>
        </footer>
      </section>
    </div>
  );
}
