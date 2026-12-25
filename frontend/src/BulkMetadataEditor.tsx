import { useState } from "react";
import { useActivity } from "./activity/ActivityContext";
import ConfirmDialog from "./ConfirmDialog";
import { CheckCircle2, X } from "lucide-react";
import { bulkMetadataFieldGroups as fieldGroups, formatOptions } from "./shared/metadataFields";
import { runBatch } from "./shared/batchProcessing";
import type { ComicInspection as Inspection } from "./shared/comicTypes";

type BulkFile = { path: string; archiveType: string };
type Props = {
  files: BulkFile[];
  embedded?: boolean;
  onClose: () => void;
  onSaved: (originalPath: string, inspection: Inspection, savedPath?: string) => void;
};



export default function BulkMetadataEditor({ files, embedded = false, onClose, onSaved }: Props) {
  const { startActivity, updateActivity, finishActivity } = useActivity();
  const [selectedFields, setSelectedFields] = useState<Set<string>>(new Set());
  const [values, setValues] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [progress, setProgress] = useState(0);
  const [results, setResults] = useState<{ path: string; ok: boolean; error?: string; warning?: string }[]>([]);
  const [finished, setFinished] = useState(false);
  const [fieldsToClearConfirmation, setFieldsToClearConfirmation] = useState<string[] | null>(null);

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
    if (fieldsBeingCleared.length) {
      setFieldsToClearConfirmation(fieldsBeingCleared);
      return;
    }
    await executeChanges();
  }

  async function executeChanges() {
    if (!selectedFields.size || saving) return;
    setSaving(true);
    setProgress(0);
    setResults([]);
    setFinished(false);
    const updates = Object.fromEntries([...selectedFields].map((field) => [field, values[field] ?? ""]));
    const activityId = startActivity("Bulk Edit", `Preparing to update ${files.length} comics`);
    const outcomes = await runBatch(files, async (file) => {
      const response = await fetch("/api/comics/save-metadata", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path: file.path, updates }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Unable to save metadata.");
      const savedPath = (payload.path as string | undefined) ?? file.path;
      if (!payload.inspection) throw new Error("Metadata was saved, but the API did not return the updated inspection.");
      onSaved(file.path, payload.inspection as Inspection, savedPath);
      return {
        warning: undefined as string | undefined,
        xmlAction: String(payload.xml_action ?? "updated"),
        writeMethod: String(payload.write_method ?? "Not reported"),
        writePriority: String(payload.write_priority ?? "Not reported"),
      };
    }, (completed, current) => {
      const latest = current[current.length - 1];
      const latestName = latest?.item.path.split(/[\\/]/).pop() ?? "Comic";
      const latestResult = latest ? (latest.ok ? "Saved" : "Failed") : "Working";
      updateActivity(activityId, {
        message: `Processed ${completed} of ${files.length} comics`,
        progress: Math.round((completed / files.length) * 100),
        detail: `${latestResult}: ${latestName}`,
      });
      setProgress(completed);
      setResults(current.map((outcome) => outcome.ok
        ? { path: outcome.item.path, ok: true, warning: outcome.value.warning }
        : { path: outcome.item.path, ok: false, error: outcome.error }));
    });
    setResults(outcomes.map((outcome) => outcome.ok
      ? { path: outcome.item.path, ok: true, warning: outcome.value.warning }
      : { path: outcome.item.path, ok: false, error: outcome.error }));

    const failed = outcomes.filter((outcome) => !outcome.ok);
    const succeeded = outcomes.length - failed.length;
    const failureDetails = failed.slice(0, 5).map((outcome) => `${outcome.item.path}: ${outcome.error}`).join(" | ");
    const successful = outcomes.filter((outcome) => outcome.ok);
    const actionCounts = successful.reduce<Record<string, number>>((counts, outcome) => {
      const action = outcome.value.xmlAction === "created" ? "created" : "updated";
      counts[action] = (counts[action] ?? 0) + 1;
      return counts;
    }, {});
    const methodCounts = successful.reduce<Record<string, number>>((counts, outcome) => {
      const method = `${outcome.value.writeMethod} (${outcome.value.writePriority})`;
      counts[method] = (counts[method] ?? 0) + 1;
      return counts;
    }, {});
    const actionSummary = Object.entries(actionCounts).map(([action, count]) => `${count} ${action}`).join(", ");
    const methodSummary = Object.entries(methodCounts).map(([method, count]) => `${method} (${count})`).join(", ");
    const fileSummary = successful.slice(0, 8).map((outcome) => {
      const filename = outcome.item.path.split(/[\\/]/).pop() ?? outcome.item.path;
      return `${filename}: ${outcome.value.xmlAction} · ${outcome.value.writeMethod} (${outcome.value.writePriority})`;
    }).join("\n");
    const successDetails = [`${succeeded} XML files: ${actionSummary}`, `Methods: ${methodSummary}`, fileSummary].filter(Boolean).join("\n");
    finishActivity(
      activityId,
      failed.length ? "error" : "success",
      failed.length ? `Bulk Edit finished: ${succeeded} saved, ${failed.length} failed` : `Bulk Edit completed: ${succeeded} comics saved`,
      [successDetails, failureDetails].filter(Boolean).join("\n\n"),
    );
    setSaving(false);
    setFinished(true);
  }

  const successCount = results.filter((result) => result.ok).length;
  const failureCount = results.length - successCount;

  return (
    <div className={embedded ? "bulk-edit-embedded" : "modal-backdrop bulk-edit-backdrop"} role={embedded ? undefined : "presentation"} onMouseDown={(event) => { if (!embedded && event.target === event.currentTarget && !saving) onClose(); }}>
      <section className={"detail-modal bulk-edit-modal" + (embedded ? " workspace-embedded-modal" : "")} role="dialog" aria-modal={!embedded} aria-labelledby="bulk-edit-title">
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
                {group.fields.map(({ field, label }) => (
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
      {fieldsToClearConfirmation && (
        <ConfirmDialog
          title="Clear metadata fields?"
          description={`This will clear ${fieldsToClearConfirmation.join(", ")} on ${files.length} selected comics. Continue?`}
          role="alertdialog"
          actions={[
            { label: "Cancel", variant: "secondary", onClick: () => setFieldsToClearConfirmation(null) },
            { label: "Clear Fields & Continue", variant: "danger", onClick: async () => { setFieldsToClearConfirmation(null); await executeChanges(); } },
          ]}
          onClose={() => setFieldsToClearConfirmation(null)}
        />
      )}
    </div>
  );
}
