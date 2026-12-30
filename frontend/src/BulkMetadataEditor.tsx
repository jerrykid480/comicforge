import { useEffect, useRef, useState } from "react";
import { useActivity } from "./activity/ActivityContext";
import ConfirmDialog from "./ConfirmDialog";
import StartButton from "./components/actions/StartButton";
import { CheckCircle2, X } from "lucide-react";
import { useMetadataFieldContract } from "./shared/metadataContract";
import { runBatch } from "./shared/batchProcessing";
import type { ComicInspection as Inspection } from "./shared/comicTypes";

type BulkFile = { path: string; archiveType: string; metadata: Record<string, unknown> };
type Props = {
  files: BulkFile[];
  embedded?: boolean;
  onClose: () => void;
  onSaved: (originalPath: string, inspection: Inspection, savedPath?: string) => void | Promise<void>;
  onOperationBusyChange?: (operationId: string, busy: boolean) => void;
  startRequest?: number;
  onStartAvailabilityChange?: (disabled: boolean) => void;
};



export default function BulkMetadataEditor({ files, embedded = false, onClose, onSaved, onOperationBusyChange, startRequest = 0, onStartAvailabilityChange }: Props) {
  const { contract: metadataContract, error: metadataContractError } = useMetadataFieldContract();
  const fieldGroups = metadataContract?.bulk_groups ?? [];
  const { startActivity, updateActivity, finishActivity } = useActivity();
  const [selectedFields, setSelectedFields] = useState<Set<string>>(new Set());
  const [values, setValues] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [progress, setProgress] = useState(0);
  const [results, setResults] = useState<{ path: string; ok: boolean; error?: string; warning?: string }[]>([]);
  const [finished, setFinished] = useState(false);
  const [fieldsToClearConfirmation, setFieldsToClearConfirmation] = useState<string[] | null>(null);
  const lastStartRequest = useRef(startRequest);
  const [activeGroupTitle, setActiveGroupTitle] = useState<string | null>(null);
  const activeGroup = fieldGroups.find((group) => group.title === activeGroupTitle) ?? fieldGroups[0] ?? null;
  const activeGroupIndex = activeGroup ? fieldGroups.indexOf(activeGroup) : -1;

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
    if (!metadataContract || !selectedFields.size || saving) return;
    setSaving(true);
    onOperationBusyChange?.("bulk-edit", true);
    setProgress(0);
    setResults([]);
    setFinished(false);
    const selectedUpdates = Object.fromEntries([...selectedFields].map((field) => [field, values[field] ?? ""]));
    const activityId = startActivity("Bulk Edit", `Preparing to update ${files.length} comics`);
    try {
    const outcomes = await runBatch(files, async (file) => {
      const completeUpdates: Record<string, unknown> = Object.fromEntries(
        metadataContract.fields
          .filter((field) => !field.read_only_extension)
          .map((field) => [field.field, file.metadata[field.field] ?? null]),
      );
      completeUpdates.pages = Array.isArray(file.metadata.pages) ? file.metadata.pages : null;
      Object.assign(completeUpdates, selectedUpdates);
      const response = await fetch("/api/comics/save-metadata", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path: file.path, updates: completeUpdates }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Unable to save metadata.");
      const savedPath = (payload.path as string | undefined) ?? file.path;
      if (!payload.inspection) throw new Error("Metadata was saved, but the API did not return the updated inspection.");
      await onSaved(file.path, payload.inspection as Inspection, savedPath);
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
    setFinished(true);
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : "Bulk Edit failed.";
      finishActivity(activityId, "error", "Bulk Edit failed", message);
      setResults(files.map((file) => ({ path: file.path, ok: false, error: message })));
      setFinished(true);
    } finally {
      setSaving(false);
      onOperationBusyChange?.("bulk-edit", false);
    }
  }

  useEffect(() => {
    if (startRequest === lastStartRequest.current) return;
    lastStartRequest.current = startRequest;
    void applyChanges();
  }, [startRequest]);

  useEffect(() => {
    onStartAvailabilityChange?.(!selectedFields.size || saving || finished);
  }, [selectedFields.size, saving, finished, onStartAvailabilityChange]);

  const successCount = results.filter((result) => result.ok).length;
  const failureCount = results.length - successCount;

  if (metadataContractError) return <p className="error-message" role="alert">{metadataContractError}</p>;
  if (!metadataContract) return <p className="muted" role="status">Loading metadata field definitions...</p>;

  return (
    <div className={embedded ? "bulk-edit-embedded" : "modal-backdrop bulk-edit-backdrop"} role={embedded ? undefined : "presentation"} onMouseDown={(event) => { if (!embedded && event.target === event.currentTarget && !saving) onClose(); }}>
      <section className={"detail-modal bulk-edit-modal" + (embedded ? " workspace-embedded-modal" : "")} role={embedded ? "region" : "dialog"} aria-modal={embedded ? undefined : true} aria-labelledby="bulk-edit-title">
        <header className="modal-header">
          <div>
            <p className="eyebrow" id="bulk-edit-title">BATCH METADATA EDITING</p>
            <p className="modal-subtitle">Apply the same selected metadata fields to {files.length} comics.</p>
          </div>
          <button className="icon-button" aria-label="Close bulk editor" onClick={onClose} disabled={saving}><X size={19} /></button>
        </header>
        <div className="bulk-edit-guidance">
          Select only the fields you want to change. Unselected fields stay as they are. Selecting a field and leaving it blank clears that field on every selected comic.
        </div>
        <div className="bulk-edit-tabs" role="tablist" aria-label="Bulk edit metadata groups">
          {fieldGroups.map((group, index) => (
            <button
              type="button"
              role="tab"
              id={`bulk-edit-tab-${index}`}
              aria-selected={activeGroupIndex === index}
              aria-controls="bulk-edit-active-group"
              className={activeGroupIndex === index ? "active" : ""}
              key={group.title}
              onClick={() => setActiveGroupTitle(group.title)}
              disabled={saving}
            >
              {group.title}
            </button>
          ))}
        </div>
        <div
          className="bulk-edit-fields"
          id="bulk-edit-active-group"
          role="tabpanel"
          aria-labelledby={activeGroupIndex >= 0 ? `bulk-edit-tab-${activeGroupIndex}` : undefined}
        >
          {activeGroup ? (
            <section className="bulk-edit-group" key={activeGroup.title}>
              <h3>{activeGroup.title}</h3>
              <div className="bulk-edit-grid">
                {activeGroup.fields.map(({ field, label, control, multiline, options = [] }) => (
                  <label className={"bulk-edit-field" + (multiline ? " wide" : "")} key={field}>
                    <span className="bulk-edit-field-heading">
                      <input type="checkbox" checked={selectedFields.has(field)} onChange={(event) => toggleField(field, event.target.checked)} disabled={saving || finished} />
                      {label}
                    </span>
                    {control === "select" ? (
                      <select value={values[field] ?? ""} onChange={(event) => setValues((current) => ({ ...current, [field]: event.target.value }))} disabled={!selectedFields.has(field) || saving || finished}>
                        <option value="">Clear this field</option>
                        {options.map((value) => <option key={value} value={value}>{value}</option>)}
                      </select>
                    ) : multiline ? (
                      <textarea rows={3} value={values[field] ?? ""} onChange={(event) => setValues((current) => ({ ...current, [field]: event.target.value }))} disabled={!selectedFields.has(field) || saving || finished} placeholder="Leave blank to clear" />
                    ) : (
                      <input value={values[field] ?? ""} onChange={(event) => setValues((current) => ({ ...current, [field]: event.target.value }))} disabled={!selectedFields.has(field) || saving || finished} placeholder="Leave blank to clear" />
                    )}
                  </label>
                ))}
              </div>
            </section>
          ) : (
            <p className="muted" role="status">No bulk-editable metadata fields are available.</p>
          )}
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
          {!finished && (
            <>
              {!embedded && <StartButton onClick={applyChanges} disabled={!selectedFields.size || saving} loading={saving} loadingLabel="Applying..." />}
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
