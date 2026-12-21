import { useState } from "react";
import { CheckCircle2, X } from "lucide-react";

type BulkFile = { path: string; archiveType: string };
type Inspection = {
  filename: string;
  archive_type: string;
  valid: boolean;
  entry_count: number;
  page_count: number;
  cover_entry: string | null;
  file_size_bytes: number;
  metadata_source: string | null;
  metadata: Record<string, any> | null;
  pages: string[];
};

type Props = {
  files: BulkFile[];
  onClose: () => void;
  onSaved: (originalPath: string, inspection: Inspection, savedPath?: string) => void;
};

const fieldGroups = [
  { title: "Issue", fields: [
    ["series", "Series"], ["issue_number", "Issue number"], ["title", "Issue title"],
    ["volume", "Volume"], ["count", "Series issue count"], ["publisher", "Publisher"],
    ["imprint", "Imprint"], ["year", "Year"], ["month", "Month"], ["day", "Day"],
    ["format", "Format"], ["language", "Language (ISO)"], ["age_rating", "Age rating"],
    ["alternate_series", "Alternate series"], ["alternate_number", "Alternate number"],
    ["alternate_count", "Alternate count"],
  ] },
  { title: "Credits", fields: [
    ["writer", "Writer"], ["penciller", "Penciller"], ["inker", "Inker"],
    ["colorist", "Colorist"], ["letterer", "Letterer"], ["cover_artist", "Cover artist"],
    ["editor", "Editor"],
  ] },
  { title: "Story & Content", fields: [
    ["summary", "Summary"], ["genre", "Genre"], ["characters", "Characters"],
    ["teams", "Teams"], ["locations", "Locations"], ["story_arc", "Story arc"],
    ["series_group", "Series group"], ["main_character_or_team", "Main character or team"],
    ["review", "Review"],
  ] },
  { title: "Notes & Sources", fields: [
    ["notes", "Notes"], ["web", "Web URL"], ["community_rating", "Community rating (0 to 5)"],
  ] },
  { title: "Technical", fields: [
    ["black_and_white", "Black and white"], ["manga", "Manga"], ["scan_information", "Scan information"],
  ] },
] as const;

const formatOptions = ["Annual", "Anthology", "Crossover", "Director's Cut", "Graphic Novel", "Hard Cover", "Manga", "One-Shot", "Prestige", "Series", "Trade Paperback", "Webcomic"];

export default function BulkMetadataEditor({ files, onClose, onSaved }: Props) {
  const [selectedFields, setSelectedFields] = useState<Set<string>>(new Set());
  const [values, setValues] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [progress, setProgress] = useState(0);
  const [results, setResults] = useState<{ path: string; ok: boolean; error?: string; warning?: string }[]>([]);
  const [finished, setFinished] = useState(false);

  function toggleField(field: string, checked: boolean) {
    setSelectedFields((current) => {
      const next = new Set(current);
      if (checked) next.add(field);
      else next.delete(field);
      return next;
    });
  }

  async function applyChanges() {
    if (!selectedFields.size || saving) return;
    const fieldsBeingCleared = [...selectedFields].filter((field) => !(values[field] ?? "").trim());
    if (fieldsBeingCleared.length && !window.confirm(
      "This will clear " + fieldsBeingCleared.join(", ") + " on " + files.length + " selected comics. Continue?"
    )) return;
    setSaving(true);
    setProgress(0);
    setResults([]);
    setFinished(false);
    const updates = Object.fromEntries([...selectedFields].map((field) => [field, values[field] ?? ""]));
    const outcomes: { path: string; ok: boolean; error?: string; warning?: string }[] = [];

    for (let index = 0; index < files.length; index += 1) {
      const file = files[index];
      try {
        const response = await fetch("/api/comics/save-metadata", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ path: file.path, updates }),
        });
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.detail ?? "Unable to save metadata.");

        const savedPath = (payload.path as string | undefined) ?? file.path;
        let refreshedInspection = payload.inspection as Inspection | undefined;
        let refreshWarning: string | undefined;
        try {
          const refreshResponse = await fetch("/api/comics/inspect-mapped", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ paths: [savedPath] }),
          });
          const refreshPayload = await refreshResponse.json();
          if (!refreshResponse.ok) throw new Error(refreshPayload.detail ?? "Inspection request failed.");
          const refreshedResult = (refreshPayload.results as { ok: boolean; inspection?: Inspection; error?: string }[] | undefined)?.[0];
          if (!refreshedResult?.ok || !refreshedResult.inspection) {
            throw new Error(refreshedResult?.error ?? "The refreshed inspection did not return comic details.");
          }
          refreshedInspection = refreshedResult.inspection;
        } catch (reason) {
          refreshWarning = "Metadata was saved, but the comic details could not be refreshed: "
            + (reason instanceof Error ? reason.message : "Inspection failed.");
        }

        if (refreshedInspection) onSaved(file.path, refreshedInspection, savedPath);
        outcomes.push({ path: file.path, ok: true, warning: refreshWarning });
      } catch (reason) {
        outcomes.push({
          path: file.path,
          ok: false,
          error: reason instanceof Error ? reason.message : "Unable to save metadata.",
        });
      }
      setProgress(index + 1);
      setResults([...outcomes]);
    }

    setSaving(false);
    setFinished(true);
  }

  const successCount = results.filter((result) => result.ok).length;
  const failureCount = results.length - successCount;

  return (
    <div className="modal-backdrop bulk-edit-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget && !saving) onClose(); }}>
      <section className="detail-modal bulk-edit-modal" role="dialog" aria-modal="true" aria-labelledby="bulk-edit-title">
        <header className="modal-header">
          <div>
            <p className="eyebrow">BATCH METADATA UPDATE</p>
            <h2 id="bulk-edit-title">Bulk edit comics</h2>
            <p className="modal-subtitle">Apply the same selected metadata fields to {files.length} comics.</p>
          </div>
          <button className="icon-button" aria-label="Close bulk editor" onClick={onClose} disabled={saving}><X size={19} /></button>
        </header>
        <div className="bulk-edit-guidance">
          Select only the fields you want to change. Unselected fields stay as they are. Selecting a field and leaving it blank clears that field on every selected comic.
        </div>
        <div className="bulk-edit-fields">
          {fieldGroups.map((group) => (
            <section className="bulk-edit-group" key={group.title}>
              <h3>{group.title}</h3>
              <div className="bulk-edit-grid">
                {group.fields.map(([field, label]) => (
                  <label className={"bulk-edit-field" + (field === "summary" || field === "review" || field === "notes" || field === "scan_information" ? " wide" : "")} key={field}>
                    <span className="bulk-edit-field-heading">
                      <input type="checkbox" checked={selectedFields.has(field)} onChange={(event) => toggleField(field, event.target.checked)} disabled={saving || finished} />
                      {label}
                    </span>
                    {field === "format" ? (
                      <select value={values[field] ?? ""} onChange={(event) => setValues((current) => ({ ...current, [field]: event.target.value }))} disabled={!selectedFields.has(field) || saving || finished}>
                        <option value="">Clear this field</option>
                        {formatOptions.map((format) => <option key={format} value={format}>{format}</option>)}
                      </select>
                    ) : field === "black_and_white" || field === "manga" ? (
                      <select value={values[field] ?? ""} onChange={(event) => setValues((current) => ({ ...current, [field]: event.target.value }))} disabled={!selectedFields.has(field) || saving || finished}>
                        <option value="">Clear this field</option>
                        {(field === "manga" ? ["Unknown", "No", "Yes", "YesAndRightToLeft"] : ["Unknown", "No", "Yes"]).map((value) => <option key={value} value={value}>{value}</option>)}
                      </select>
                    ) : field === "summary" || field === "review" || field === "notes" || field === "scan_information" ? (
                      <textarea rows={3} value={values[field] ?? ""} onChange={(event) => setValues((current) => ({ ...current, [field]: event.target.value }))} disabled={!selectedFields.has(field) || saving || finished} placeholder="Leave blank to clear" />
                    ) : (
                      <input value={values[field] ?? ""} onChange={(event) => setValues((current) => ({ ...current, [field]: event.target.value }))} disabled={!selectedFields.has(field) || saving || finished} placeholder="Leave blank to clear" />
                    )}
                  </label>
                ))}
              </div>
            </section>
          ))}
        </div>
        {(saving || finished) && (
          <div className="bulk-edit-progress" role="status">
            <div className="bulk-edit-progress-heading">
              <strong>{saving ? "Applying updates..." : "Bulk edit complete"}</strong>
              <span>{progress} / {files.length}</span>
            </div>
            <div className="bulk-edit-progress-track"><span style={{ width: (progress / files.length * 100) + "%" }} /></div>
            {finished && <p><CheckCircle2 size={15} /> {successCount} saved, {failureCount} failed. Each file was processed separately.</p>}
            {results.filter((result) => result.warning).map((result) => (
              <p className="bulk-edit-failure" key={result.path}><strong>{result.path}</strong>: {result.warning}</p>
            ))}
            {results.filter((result) => !result.ok).map((result) => (
              <p className="bulk-edit-failure" key={result.path}><strong>{result.path}</strong>: {result.error}</p>
            ))}
          </div>
        )}
        <footer className="modal-footer">
          <span>{selectedFields.size} field(s) selected</span>
          {finished ? (
            <button className="primary-button" onClick={onClose}>Done</button>
          ) : (
            <>
              <button className="secondary-button" onClick={onClose} disabled={saving}>Cancel</button>
              <button className="primary-button" onClick={() => void applyChanges()} disabled={!selectedFields.size || saving}>
                {saving ? "Saving..." : "Apply to selected comics"}
              </button>
            </>
          )}
        </footer>
      </section>
    </div>
  );
}
