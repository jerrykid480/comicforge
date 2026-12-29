import { useEffect, useMemo, useRef, useState } from "react";
import { Copy, ImagePlus, Pencil, X } from "lucide-react";
import { useMetadataFieldContract } from "../../../shared/metadataContract";
import { normalizeProductNotes } from "../../../shared/productProvenance";
import type { ComicInspection as Inspection, ComicMetadata } from "../../../shared/comicTypes";
import ConfirmDialog from "../../../ConfirmDialog";
import { useActivity } from "../../../activity/ActivityContext";

import type { ComicPage, EditMetadataFieldsProps } from "../metadataTypes";

type Tab = string;

const summaryAllowedTags = new Set(["P", "BR", "B", "STRONG", "I", "EM", "U", "UL", "OL", "LI", "BLOCKQUOTE", "A"]);
const summaryDropTags = new Set(["SCRIPT", "STYLE", "IFRAME", "OBJECT", "EMBED", "SVG", "MATH", "TEMPLATE"]);

function sanitizeSummaryHtml(html: string): string {
  const parsed = new DOMParser().parseFromString(html, "text/html");

  function copySafeNode(node: Node, parent: Node): void {
    if (node.nodeType === Node.TEXT_NODE) {
      parent.appendChild(document.createTextNode(node.textContent ?? ""));
      return;
    }
    if (!(node instanceof Element)) return;
    if (summaryDropTags.has(node.tagName)) return;
    if (!summaryAllowedTags.has(node.tagName)) {
      node.childNodes.forEach((child) => copySafeNode(child, parent));
      return;
    }

    const safeElement = document.createElement(node.tagName.toLowerCase());
    if (node.tagName === "A") {
      const href = node.getAttribute("href") ?? "";
      if (/^https?:\/\//i.test(href)) {
        safeElement.setAttribute("href", href);
        safeElement.setAttribute("rel", "noopener noreferrer");
      }
    }
    node.childNodes.forEach((child) => copySafeNode(child, safeElement));
    parent.appendChild(safeElement);
  }

  const clean = document.createElement("div");
  parsed.body.childNodes.forEach((node) => copySafeNode(node, clean));
  return clean.textContent?.trim() ? clean.innerHTML : "";
}

function formatArchiveWriteMethod(payload: { write_method?: string; write_priority?: string }): string {
  return `Method: ${payload.write_method ?? "Not reported"} (${payload.write_priority ?? "Not reported"})`;
}
export function normalizePages(metadata: ComicMetadata, pageNames: string[]): ComicPage[] {
  if (Array.isArray(metadata?.pages)) {
    return metadata.pages.map((page: any) => ({
      image: Number(page.image),
      type: String(page.type ?? ""),
      ...(page.double_page === true || page.double_page === false ? { double_page: page.double_page } : {}),
      ...(page.bookmark ? { bookmark: String(page.bookmark) } : {}),
      ...(page.key ? { key: String(page.key) } : {}),
      ...(Number.isInteger(page.image_size) ? { image_size: Number(page.image_size) } : {}),
      ...(Number.isInteger(page.image_width) ? { image_width: Number(page.image_width) } : {}),
      ...(Number.isInteger(page.image_height) ? { image_height: Number(page.image_height) } : {}),
    }));
  }
  return pageNames.map((_, image) => ({ image, type: "Story", double_page: false }));
}

export default function EditMetadataFields({ path, productName, metadata, metadataSource, filenameDerivedFields: filenameDerivedFieldsProp, pageNames, coverEntry, proposedMetadata, selectedProposalFields: selectedProposalFieldsProp, onProposalSelectionChange, seriesYear, pendingDraft, saveRequest = 0, tagsActionRequest = null, issueTitleSearchControl, onDraftChange, onSaved, onOperationBusyChange }: EditMetadataFieldsProps) {
  const { contract: metadataContract, error: metadataContractError } = useMetadataFieldContract();
  const groups = Object.fromEntries((metadataContract?.groups ?? []).map((group) => [group.name, group.fields]));
  const contractTabs = (metadataContract?.groups ?? []).map((group) => group.name);
  const preferredTabOrder: Tab[] = ["Issue", "Credits", "Story & Content", "Notes & Sources", "Technical & Pages"];
  const tabs = [
    ...preferredTabOrder.filter((tab) => contractTabs.includes(tab)),
    ...contractTabs.filter((tab) => !preferredTabOrder.includes(tab)),
  ];
  const fieldDefinitions = Object.fromEntries((metadataContract?.fields ?? []).map((field) => [field.field, field]));
  const pageTypes = metadataContract?.page_types ?? [];
  const filenameDerivedFields = useMemo(
    () => new Set(filenameDerivedFieldsProp ?? (metadataSource === "Filename" ? Object.keys(metadata ?? {}) : [])),
    [filenameDerivedFieldsProp, metadataSource, metadata],
  );
  const initialPages = useMemo(() => normalizePages(metadata, pageNames), [metadata, pageNames]);
  const editableFields = (metadataContract?.fields ?? []).filter((field) => field.editable).map((field) => field.field);
  const createInitialDraft = () => Object.fromEntries(editableFields.map((field) => [field, String(metadata?.[field] ?? "")]));
  const [activeTab, setActiveTab] = useState<Tab>("Issue");
  const metadataTabRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const [officialSeriesEditorOpen, setOfficialSeriesEditorOpen] = useState(false);
  const [selectedProposalFields, setSelectedProposalFields] = useState<Set<string>>(() => new Set(
    selectedProposalFieldsProp ?? Object.entries(proposedMetadata ?? {}).filter(([, value]) => value.trim()).map(([field]) => field),
  ));
  const [draft, setDraft] = useState<Record<string, string>>(() => pendingDraft?.draft ?? createInitialDraft());
  const [pages, setPages] = useState<ComicPage[]>(() => pendingDraft?.pages ?? initialPages);
  const [pagesTouched, setPagesTouched] = useState(() => pendingDraft?.pagesTouched ?? false);
  const [replacementCover, setReplacementCover] = useState<File | null>(() => pendingDraft?.replacementCover ?? null);
  const [replacementPreviewUrl, setReplacementPreviewUrl] = useState<string | null>(null);
  const [replaceCoverOpen, setReplaceCoverOpen] = useState(false);
  const [coverDragActive, setCoverDragActive] = useState(false);
  const [coverSelectionError, setCoverSelectionError] = useState<string | null>(null);
  const coverFileInputRef = useRef<HTMLInputElement>(null);
  const replaceCoverTriggerRef = useRef<HTMLButtonElement>(null);
  const [filenameSuggestionsDismissed, setFilenameSuggestionsDismissed] = useState(false);
  const suppressDraftSyncRef = useRef(false);
  useEffect(() => {
    if (pendingDraft) return;
    const initialDraft = createInitialDraft();
    const proposedEntries = Object.entries(proposedMetadata ?? {}).filter(([, value]) => value.trim());
    const selectedFields = new Set(selectedProposalFieldsProp ?? proposedEntries.map(([field]) => field));
    for (const [field, value] of proposedEntries) {
      if (selectedFields.has(field)) initialDraft[field] = value;
    }
    setDraft(initialDraft);
    setSelectedProposalFields(selectedFields);
    setPages(initialPages);
    setPagesTouched(false);
    setReplacementCover(null);
    setFilenameSuggestionsDismissed(false);
  }, [path, metadata, initialPages, metadataContract]);
  const previousProposedMetadataRef = useRef(proposedMetadata);
  useEffect(() => {
    if (!proposedMetadata) {
      previousProposedMetadataRef.current = null;
      return;
    }
    if (previousProposedMetadataRef.current === proposedMetadata) return;
    previousProposedMetadataRef.current = proposedMetadata;
    const proposedEntries = Object.entries(proposedMetadata).filter(([, value]) => value.trim());
    const selectedFields = new Set(selectedProposalFieldsProp ?? proposedEntries.map(([field]) => field));
    setSelectedProposalFields(selectedFields);
    setDraft((current) => {
      const next = { ...current };
      for (const [field, value] of proposedEntries) {
        if (selectedFields.has(field)) next[field] = value;
      }
      return next;
    });
  }, [proposedMetadata]);
  const { startActivity, updateActivity, finishActivity } = useActivity();
  const [saving, setSaving] = useState(false);
  const [deleteXmlConfirmationOpen, setDeleteXmlConfirmationOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!replacementCover) { setReplacementPreviewUrl(null); return; }
    const url = URL.createObjectURL(replacementCover);
    setReplacementPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [replacementCover]);

  useEffect(() => {
    if (!replaceCoverOpen) return;
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") { setReplaceCoverOpen(false); return; }
      if (event.key !== "Tab") return;
      const modal = document.querySelector<HTMLElement>(".replace-cover-modal");
      const focusable = modal?.querySelectorAll<HTMLElement>('button:not([disabled]), input:not([disabled]):not([type="file"]), [tabindex="0"]');
      if (!focusable?.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    };
    document.addEventListener("keydown", handleKeyDown);
    document.addEventListener("paste", handleCoverPaste, true);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("paste", handleCoverPaste, true);
      if (previousFocus?.isConnected) previousFocus.focus();
    };
  }, [replaceCoverOpen]);

  function chooseReplacementCover(file: File | null) {
    if (!file) return;
    if (!file.type.startsWith("image/")) { setCoverSelectionError("Choose an image file to replace the cover."); return; }
    setReplacementCover(file);
    setCoverSelectionError(null);
    setError(null);
  }

  function handleCoverPaste(event: ClipboardEvent) {
    const item = Array.from(event.clipboardData?.items ?? []).find((entry) => entry.kind === "file" && entry.type.startsWith("image/"));
    const file = item?.getAsFile() ?? null;
    if (!file) return;
    event.preventDefault();
    chooseReplacementCover(file);
  }

  const changedFields = Object.entries(draft).filter(([field, value]) => field === "notes"
    ? normalizeProductNotes(value, productName) !== normalizeProductNotes(metadata?.[field], productName)
    : value !== String(metadata?.[field] ?? ""));
  // Filename-derived suggestions are valid metadata candidates and can be saved
  // immediately, while remaining visually marked as new until written.
  const filenameHasValues = metadataSource === "Filename" && !filenameSuggestionsDismissed && Object.values(draft).some((value) => value.trim());
  const embeddedXmlFilenameValues = [...filenameDerivedFields].some((field) => String(draft[field] ?? "").trim());
  const hasChanges = metadataSource === "Filename"
    ? filenameHasValues || pagesTouched || Boolean(replacementCover)
    : changedFields.length > 0 || embeddedXmlFilenameValues || pagesTouched || Boolean(replacementCover);
  useEffect(() => {
    if (!onDraftChange) return;
    if (suppressDraftSyncRef.current) {
      suppressDraftSyncRef.current = false;
      onDraftChange(null);
      return;
    }
    if (!hasChanges) {
      onDraftChange(null);
      return;
    }
    let updates: Record<string, unknown> = metadataSource === "Filename"
      ? Object.fromEntries(Object.entries(draft).filter(([, value]) => value.trim()))
      : Object.fromEntries([
        ...[...filenameDerivedFields].filter((field) => String(draft[field] ?? "").trim()).map((field) => [field, draft[field]]),
        ...changedFields.map(([field, value]) => [field, value]),
      ]);
    if (pagesTouched) updates.pages = pages;
    onDraftChange({ draft, pages, pagesTouched, updates, seriesYear: seriesYear ?? null, coverReplacementPending: Boolean(replacementCover), replacementCover });
  }, [draft, pages, pagesTouched, metadata, metadataSource, filenameDerivedFields, seriesYear, onDraftChange, filenameSuggestionsDismissed, replacementCover]);
  const tabHasChanges = (tab: Tab) => {
    if (metadataSource === "Filename" && filenameSuggestionsDismissed) return false;
    if (tab === "Technical & Pages" && pagesTouched) return true;
    const fields = tab === "Technical & Pages"
      ? ["black_and_white", "manga", "scan_information"]
      : [...(groups[tab] ?? []).map(({ field }) => field), ...(tab === "Issue" ? ["official_series"] : [])];
    return fields.some((field) => changedFields.some(([changedField]) => changedField === field)
      || (filenameDerivedFields.has(field) && Boolean(String(draft[field] ?? "").trim()))
      || (selectedProposalFields.has(field) && hasProposal(field)));
  };
  const updateField = (field: string, value: string) => {
    setFilenameSuggestionsDismissed(false);
    setDraft((current) => ({ ...current, [field]: value }));
  };

  const valueClass = (field: string) => {
    const value = String(draft[field] ?? "");
    if (!value) return "";
    if (metadataSource === "Filename" || filenameDerivedFields.has(field)) return "metadata-value-new";
    if (value === String(metadata?.[field] ?? "")) return "metadata-value-existing";
    return String(metadata?.[field] ?? "").trim() ? "metadata-value-replaced" : "metadata-value-new";
  };

  const hasProposal = (field: string) => {
    const proposed = proposedMetadata?.[field];
    if (!proposed?.trim()) return false;
    if (field === "notes") {
      return normalizeProductNotes(proposed, productName)
        !== normalizeProductNotes(metadata?.[field], productName);
    }
    return proposed !== String(metadata?.[field] ?? "");
  };

  function toggleProposal(field: string, checked: boolean) {
    const next = new Set(selectedProposalFields);
    if (checked) next.add(field);
    else next.delete(field);
    setSelectedProposalFields(next);
    onProposalSelectionChange?.([...next]);
    setFilenameSuggestionsDismissed(false);
    setDraft((current) => ({
      ...current,
      [field]: checked
        ? String(proposedMetadata?.[field] ?? "")
        : String(metadata?.[field] ?? ""),
    }));
  }

  async function saveMetadata() {
    if (!hasChanges || saving) return;
    setSaving(true);
    onOperationBusyChange?.("metadata-save", true);
    const activityId = startActivity(replacementCover ? "Save ComicInfo.xml + Replace Cover" : "Save ComicInfo.xml", "");
    setError(null);
    let updates: Record<string, unknown> = metadataSource === "Filename"
      ? Object.fromEntries(Object.entries(draft).filter(([, value]) => value.trim()))
      : Object.fromEntries([
        ...[...filenameDerivedFields].filter((field) => String(draft[field] ?? "").trim()).map((field) => [field, draft[field]]),
        ...changedFields.map(([field, value]) => [field, value]),
      ]);
    if (pagesTouched) updates.pages = pages;
    if (replacementCover && Object.keys(updates).length === 0) updates.page_count = pageNames.length;
    try {
      const comparisonUpdates = Object.fromEntries(
        Object.entries(updates).filter(([field]) => field !== "pages"),
      );
      const comparisonResponse = await fetch("/api/comics/metadata-comparison", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          baseline: metadata ?? {},
          updates: comparisonUpdates,
          filename_derived_fields: metadataSource === "Filename"
            ? Object.keys(comparisonUpdates)
            : [...filenameDerivedFields],
        }),
      });
      if (!comparisonResponse.ok) {
        const payload = await comparisonResponse.json();
        throw new Error(payload.detail ?? "Unable to compare ComicInfo metadata.");
      }
      const comparison = await comparisonResponse.json();
      const authoritativeFields = new Set<string>([
        ...(comparison.changed_fields ?? []),
        ...(comparison.filename_fields_to_write ?? []),
      ]);
      updates = Object.fromEntries(Object.entries(updates).filter(([field]) =>
        field === "pages" || authoritativeFields.has(field)
      ));
      // The cover-save endpoint requires a non-empty metadata update object,
      // even when the only requested change is the replacement image.
      if (replacementCover && !Object.keys(updates).length) {
        updates.page_count = pageNames.length;
      }
      if (!Object.keys(updates).length && !replacementCover) {
        finishActivity(activityId, "success", "No changes", "The backend found no meaningful metadata differences.");
        suppressDraftSyncRef.current = true;
        onDraftChange?.(null);
        setDraft(Object.fromEntries(editableFields.map((field) => [
          field, String(metadata?.[field] ?? ""),
        ])));
        setSelectedProposalFields(new Set());
        setFilenameSuggestionsDismissed(metadataSource === "Filename");
        return;
      }
      let response: Response;
      if (replacementCover) {
        const form = new FormData();
        form.append("path", path);
        form.append("updates", JSON.stringify(updates));
        form.append("replacement_cover", replacementCover);
        if (seriesYear) form.append("series_year", seriesYear);
        response = await fetch("/api/comics/save-metadata-with-cover?progress=true", {
          method: "POST",
          body: form,
        });
      } else {
        response = await fetch("/api/comics/save-metadata?progress=true", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ path, updates, series_year: seriesYear ?? null }),
        });
      }
      if (!response.ok) {
        const payload = await response.json();
        throw new Error(payload.detail ?? "Unable to save ComicInfo metadata.");
      }
      if (!response.body) throw new Error("The save response did not include progress data.");
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffered = "";
      let payload: any = null;
      while (true) {
        const { value, done } = await reader.read();
        buffered += decoder.decode(value ?? new Uint8Array(), { stream: !done });
        const lines = buffered.split("\n");
        buffered = lines.pop() ?? "";
        for (const line of lines) {
          if (!line.trim()) continue;
          const event = JSON.parse(line);
          if (event.type === "progress") { const percent = Number(event.percent); updateActivity(activityId, { progress: percent, message: "" }); }
          else if (event.type === "error") throw new Error(event.detail ?? "Unable to save ComicInfo metadata.");
          else if (event.type === "complete") payload = event.data;
        }
        if (done) break;
      }
      if (!payload) throw new Error("The save ended without a completion result.");
      const actionLabel = payload.cover_replaced ? "Cover replaced · XML saved" : payload.xml_action === "created" ? "XML created" : "XML updated";
      finishActivity(
        activityId,
        "success",
        actionLabel,
        `File: ${payload.path ?? path} · ${formatArchiveWriteMethod(payload)}`,
      );
      // Prevent the old editor draft from being re-registered while the parent
      // installs the inspection returned by the successful archive save.
      suppressDraftSyncRef.current = true;
      onDraftChange?.(null);
      await onSaved(payload.inspection as Inspection, payload.path as string | undefined, Boolean(payload.cover_replaced));
      setActiveTab("Issue");
      setPagesTouched(false);
      setReplacementCover(null);
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : "Unable to save ComicInfo metadata.";
      finishActivity(activityId, "error", "Save failed", `File: ${path} · ${message}`);
      setError(message);
    } finally {
      setSaving(false);
      onOperationBusyChange?.("metadata-save", false);
    }
  }

  const previousSaveRequestRef = useRef(saveRequest);
  useEffect(() => {
    if (previousSaveRequestRef.current === saveRequest) return;
    previousSaveRequestRef.current = saveRequest;
    void saveMetadata();
  }, [saveRequest, saveMetadata]);

  function clearStandardTags() {
    if (saving || metadataSource !== "ComicInfo.xml") return;
    setFilenameSuggestionsDismissed(false);
    setSelectedProposalFields(new Set());
    setDraft((current) => {
      const next = { ...current };
      for (const { field } of Object.values(groups).flat()) next[field] = "";
      next.official_series = "";
      return next;
    });
    setError(null);
  }

  function discardChanges() {
    if (saving) return;
    suppressDraftSyncRef.current = true;
    setDraft(metadataSource === "Filename"
      ? Object.fromEntries(editableFields.map((field) => [field, ""]))
      : Object.fromEntries(Object.entries(createInitialDraft()).map(([field, value]) => [field, filenameDerivedFields.has(field) ? "" : value])));
    setFilenameSuggestionsDismissed(metadataSource === "Filename");
    setSelectedProposalFields(new Set());
    setPages(initialPages);
    setPagesTouched(false);
    setReplacementCover(null);
    setError(null);
    onDraftChange?.(null);
  }

  async function deleteComicInfoXml() {
    if (saving || metadataSource !== "ComicInfo.xml") return;
    setSaving(true);
    onOperationBusyChange?.("metadata-delete", true);
    const activityId = startActivity("Delete ComicInfo.xml", "");
    setError(null);
    try {
      const response = await fetch("/api/comics/delete-tags?progress=true", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path }),
      });
      if (!response.ok) {
        const payload = await response.json();
        throw new Error(payload.detail ?? "Unable to delete ComicInfo.xml.");
      }
      if (!response.body) throw new Error("The delete response did not include progress data.");
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffered = "";
      let payload: any = null;
      while (true) {
        const { value, done } = await reader.read();
        buffered += decoder.decode(value ?? new Uint8Array(), { stream: !done });
        const lines = buffered.split("\n");
        buffered = lines.pop() ?? "";
        for (const line of lines) {
          if (!line.trim()) continue;
          const event = JSON.parse(line);
          if (event.type === "progress") { const percent = Number(event.percent); updateActivity(activityId, { progress: percent, message: "" }); }
          else if (event.type === "error") throw new Error(event.detail ?? "Unable to delete ComicInfo.xml.");
          else if (event.type === "complete") payload = event.data;
        }
        if (done) break;
      }
      if (!payload) throw new Error("The delete operation ended without a completion result.");
      finishActivity(
        activityId,
        "success",
        "XML deleted",
        `File: ${payload.path ?? path} · ${formatArchiveWriteMethod(payload)}`,
      );
      onDraftChange?.(null);
      await onSaved(payload.inspection as Inspection, payload.path as string | undefined);
      setSelectedProposalFields(new Set());
      setPagesTouched(false);
      setActiveTab("Issue");
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : "Unable to delete ComicInfo.xml.";
      finishActivity(activityId, "error", "Delete XML failed", `File: ${path} · ${message}`);
      setError(message);
    } finally {
      setSaving(false);
      onOperationBusyChange?.("metadata-delete", false);
    }
  }

  const tagsActionHandlersRef = useRef({ clear: clearStandardTags, delete: () => setDeleteXmlConfirmationOpen(true), reject: discardChanges });
  tagsActionHandlersRef.current = { clear: clearStandardTags, delete: () => setDeleteXmlConfirmationOpen(true), reject: discardChanges };
  const previousTagsActionRef = useRef(tagsActionRequest?.id ?? 0);
  useEffect(() => {
    if (!tagsActionRequest || previousTagsActionRef.current === tagsActionRequest.id) return;
    previousTagsActionRef.current = tagsActionRequest.id;
    tagsActionHandlersRef.current[tagsActionRequest.action]();
  }, [tagsActionRequest]);

  function updatePage(index: number, patch: Partial<ComicPage>) {
    setFilenameSuggestionsDismissed(false);
    setPages((current) => current.map((page) => page.image === index ? { ...page, ...patch } : page));
    setPagesTouched(true);
  }

  if (metadataContractError) return <p className="error-message" role="alert">{metadataContractError}</p>;
  if (!metadataContract) return <p className="muted" role="status">Loading metadata field definitions...</p>;

  return (
    <section className="edit-metadata-editor" aria-label="ComicInfo metadata editor">
      {error && <p className="error-message" role="alert">{error}</p>}
      <nav className="edit-group-nav" aria-label="Metadata groups" role="tablist">
        {tabs.map((tab, index) => (
          <button
            key={tab}
            ref={(element) => { metadataTabRefs.current[index] = element; }}
            id={`edit-metadata-tab-${index}`}
            type="button"
            role="tab"
            aria-selected={activeTab === tab}
            aria-controls={`edit-metadata-panel-${index}`}
            tabIndex={activeTab === tab ? 0 : -1}
            onKeyDown={(event) => {
              let nextIndex: number | null = null;
              if (event.key === "ArrowRight") nextIndex = (index + 1) % tabs.length;
              else if (event.key === "ArrowLeft") nextIndex = (index - 1 + tabs.length) % tabs.length;
              else if (event.key === "Home") nextIndex = 0;
              else if (event.key === "End") nextIndex = tabs.length - 1;
              if (nextIndex !== null) {
                event.preventDefault();
                setActiveTab(tabs[nextIndex]);
                metadataTabRefs.current[nextIndex]?.focus();
              }
            }}
            className={activeTab === tab ? "active" : ""}
            disabled={saving}
            onClick={() => setActiveTab(tab)}
          >
            {tab}
            {tabHasChanges(tab) && <span className="metadata-tab-change-dot" aria-label="Contains unsaved changes" title="Contains unsaved changes" />}
          </button>
        ))}
      </nav>
      {tabs.map((tab, index) => (
        <section
          key={tab}
          id={`edit-metadata-panel-${index}`}
          className="edit-group-content"
          role="tabpanel"
          aria-labelledby={`edit-metadata-tab-${index}`}
          hidden={activeTab !== tab}
        >
          {tab !== "Technical & Pages" ? (
            <div className="edit-metadata-fields field-grid">
              {(groups[tab] ?? []).map(({ field, label, multiline, control, options = [] }) => (
                <div className={multiline ? "edit-field wide" : "edit-field"} key={field}>
                  <div className="metadata-field-label">
                    <span className="metadata-field-name">
                      <label id={`metadata-label-${field}`} htmlFor={`metadata-field-${field}`}>{label}</label>
                      {field === "title" && issueTitleSearchControl}
                      {field === "series" && (
                        <span className="comicvine-search-preference metadata-title-search-preference">
                          <button
                            type="button"
                            className="comicvine-search-preference-trigger"
                            aria-label="Edit official series name"
                            aria-expanded={officialSeriesEditorOpen}
                            title="Edit official series name"
                            onClick={() => setOfficialSeriesEditorOpen((open) => !open)}
                          ><Pencil size={12} /></button>
                        </span>
                      )}
                      {field === "series" && officialSeriesEditorOpen && (
                        <button
                          type="button"
                          className="metadata-official-series-copy"
                          aria-label="Copy Series into Official series name"
                          title="Copy Series into Official series name"
                          disabled={!String(draft.series ?? "").trim()}
                          onClick={() => updateField("official_series", draft.series ?? "")}
                        ><Copy size={15} /></button>
                      )}
                    </span>
                    {hasProposal(field) && (
                      <label className="metadata-proposal-toggle">
                        <input type="checkbox" checked={selectedProposalFields.has(field)} onChange={(event) => toggleProposal(field, event.target.checked)} />
                        Use match
                      </label>
                    )}
                  </div>
                  {multiline
                    ? field === "summary"
                      ? <div
                          id={`metadata-field-${field}`}
                          className={`edit-summary-editor ${valueClass(field)}`}
                          role="textbox"
                          aria-labelledby={`metadata-label-${field}`}
                          aria-multiline="true"
                          contentEditable
                          suppressContentEditableWarning
                          dangerouslySetInnerHTML={{ __html: sanitizeSummaryHtml(draft.summary ?? "") }}
                          onInput={(event) => updateField("summary", sanitizeSummaryHtml(event.currentTarget.innerHTML))}
                        />
                      : <textarea
                          id={`metadata-field-${field}`}
                          className={valueClass(field)}
                          rows={field === "review" || field === "notes" ? 4 : 2}
                          value={draft[field] ?? ""}
                          onChange={(event) => updateField(field, event.target.value)}
                        />
                    : control === "select"
                      ? <select
                          id={`metadata-field-${field}`}
                          className={valueClass(field)}
                          value={draft[field] ?? ""}
                          onChange={(event) => updateField(field, event.target.value)}
                        >
                          <option value="">Not set</option>
                          {draft[field] && !options.includes(draft[field]) && <option value={draft[field]}>{draft[field]} (existing value)</option>}
                          {options.map((option) => <option key={option} value={option}>{option}</option>)}
                        </select>
                      : <input
                          id={`metadata-field-${field}`}
                          className={valueClass(field)}
                          value={draft[field] ?? ""}
                          onChange={(event) => updateField(field, event.target.value)}
                        />
                  }
                  {field === "series" && officialSeriesEditorOpen && (
                    <div className="edit-field edit-field metadata-official-series-editor">
                      <div className="metadata-official-series-heading">
                        <label htmlFor="metadata-field-official-series">Official series name</label>
                        {hasProposal("official_series") && (
                          <label className="metadata-proposal-toggle">
                            <input type="checkbox" checked={selectedProposalFields.has("official_series")} onChange={(event) => toggleProposal("official_series", event.target.checked)} />
                            Use match
                          </label>
                        )}
                      </div>
                      <input
                        id="metadata-field-official-series"
                        className={valueClass("official_series")}
                        value={draft.official_series ?? ""}
                        placeholder="Leave blank to search using Series"
                        onChange={(event) => updateField("official_series", event.target.value)}
                      />
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="edit-technical">
              <div className={replacementCover ? "metadata-cover-action has-replacement" : "metadata-cover-action"}>
                <div>
                  <strong>Front cover</strong>
                  <span>{replacementCover ? `Replacement selected: ${replacementCover.name}` : "The current cover stays unchanged unless you choose a replacement."}</span>
                </div>
                <button ref={replaceCoverTriggerRef} type="button" className="secondary-button" disabled={saving} onClick={() => setReplaceCoverOpen(true)}>
                  <ImagePlus size={15} /> Replace Cover
                </button>
              </div>
              <div className="edit-metadata-fields field-grid">
                <label className="edit-field">
                  <span className="metadata-field-label">Black and white{hasProposal("black_and_white") && <span className="metadata-proposal-toggle"><input type="checkbox" checked={selectedProposalFields.has("black_and_white")} onChange={(event) => toggleProposal("black_and_white", event.target.checked)} /> Use match</span>}</span>
                  <select className={valueClass("black_and_white")} value={draft.black_and_white ?? String(metadata?.black_and_white ?? "Unknown")} onChange={(event) => updateField("black_and_white", event.target.value)}>
                    <option value="">Not set</option>
                    {(fieldDefinitions.black_and_white?.options ?? []).map((value) => <option key={value}>{value}</option>)}
                  </select>
                </label>
                <label className="edit-field">
                  <span className="metadata-field-label">Manga{hasProposal("manga") && <span className="metadata-proposal-toggle"><input type="checkbox" checked={selectedProposalFields.has("manga")} onChange={(event) => toggleProposal("manga", event.target.checked)} /> Use match</span>}</span>
                  <select className={valueClass("manga")} value={draft.manga ?? String(metadata?.manga ?? "Unknown")} onChange={(event) => updateField("manga", event.target.value)}>
                    <option value="">Not set</option>
                    {(fieldDefinitions.manga?.options ?? []).map((value) => <option key={value}>{value}</option>)}
                  </select>
                </label>
                <label className="edit-field wide">
                  <span className="metadata-field-label">Scan information{hasProposal("scan_information") && <span className="metadata-proposal-toggle"><input type="checkbox" checked={selectedProposalFields.has("scan_information")} onChange={(event) => toggleProposal("scan_information", event.target.checked)} /> Use match</span>}</span>
                  <textarea className={valueClass("scan_information")} rows={3} value={draft.scan_information ?? String(metadata?.scan_information ?? "")} onChange={(event) => updateField("scan_information", event.target.value)} />
                </label>
              </div>
              <div className="edit-pages-heading">
                <div><strong>Page metadata</strong><span>{pageNames.length} archive image(s)</span></div>
                <small>Page types and double-page flags are written into ComicInfo.xml.</small>
              </div>
              {pages.length ? (
                <details className="edit-page-details">
                  <summary>Show page-level fields</summary>
                  <div className="edit-page-list">
                    {pages.map((page) => (
                      <div className="edit-page-row" key={page.image}>
                        <strong>Page {page.image + 1}</strong>
                        <select aria-label={`Type for page ${page.image + 1}`} value={page.type ?? ""} onChange={(event) => updatePage(page.image, { type: event.target.value })}>
                          <option value="">Not set</option>
                          {pageTypes.map((type) => <option key={type}>{type}</option>)}
                        </select>
                        <label className="metadata-page-double">
                          <span>Double page</span>
                          <select aria-label={`Double page for page ${page.image + 1}`} value={page.double_page === true ? "true" : page.double_page === false ? "false" : ""} onChange={(event) => updatePage(page.image, { double_page: event.target.value === "" ? undefined : event.target.value === "true" })}>
                            <option value="">Not set</option><option value="false">No</option><option value="true">Yes</option>
                          </select>
                        </label>
                        <input aria-label={`Bookmark for page ${page.image + 1}`} placeholder="Bookmark (optional)" value={page.bookmark ?? ""} onChange={(event) => updatePage(page.image, { bookmark: event.target.value })} />
                      </div>
                    ))}
                  </div>
                </details>
              ) : (
                <p className="muted">Page-level ComicInfo entries are not currently present. Page thumbnails and archive image ordering will be added in a later pass.</p>
              )}
            </div>
          )}
        </section>
      ))}
      {replaceCoverOpen && (
        <div className="modal-backdrop replace-cover-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setReplaceCoverOpen(false); }}>
          <section className="detail-modal replace-cover-modal" role="dialog" aria-modal="true" aria-labelledby="replace-cover-title" onMouseDown={(event) => event.stopPropagation()}>
            <header className="modal-header">
              <div><h2 id="replace-cover-title">Replace Cover</h2><p className="modal-subtitle">Choose an image to use as this comic's front cover. The existing archive filename and page position will be retained.</p></div>
              <button type="button" className="icon-button" aria-label="Close Replace Cover" onClick={() => setReplaceCoverOpen(false)}><X size={18} /></button>
            </header>
            <div className="modal-content replace-cover-content">
              <div className="metadata-cover-pair">
                <div><span>Current cover · {coverEntry ?? "Not identified"}</span><img src={`/api/comics/cover-preview?path=${encodeURIComponent(path)}`} alt="Current comic cover" /></div>
                <div><span>Replacement preview</span>{replacementPreviewUrl ? <img src={replacementPreviewUrl} alt="Selected replacement cover" /> : <div className="metadata-cover-empty">No replacement selected</div>}</div>
              </div>
              <input ref={coverFileInputRef} className="replace-cover-file-input" type="file" accept="image/*" disabled={saving} aria-label="Choose replacement cover image" onChange={(event) => { chooseReplacementCover(event.target.files?.[0] ?? null); event.currentTarget.value = ""; }} />
              {coverSelectionError && <p className="error-message" role="alert">{coverSelectionError}</p>}
              <div className={coverDragActive ? "replace-cover-dropzone active" : "replace-cover-dropzone"} role="group" aria-label="Drop an image here"
                onDragEnter={(event) => { event.preventDefault(); setCoverDragActive(true); }}
                onDragOver={(event) => { event.preventDefault(); setCoverDragActive(true); }}
                onDragLeave={(event) => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setCoverDragActive(false); }}
                onDrop={(event) => { event.preventDefault(); setCoverDragActive(false); chooseReplacementCover(event.dataTransfer.files?.[0] ?? null); }}
              >
                <ImagePlus size={24} />
                <strong>Drop an image here or paste it</strong>
                <span>Press Ctrl+V / Cmd+V anywhere in this open dialog to paste an image, or drop an image here. Use Browse Image to choose a file.</span>
                <button type="button" className="secondary-button" disabled={saving} onClick={(event) => { event.stopPropagation(); coverFileInputRef.current?.click(); }}>Browse Image</button>
              </div>
              {replacementCover && <div className="replace-cover-selected"><span>Selected: {replacementCover.name}</span><button type="button" className="secondary-button" disabled={saving} onClick={() => setReplacementCover(null)}>Remove pending replacement</button></div>}
              <small className="replace-cover-safety">The replacement is staged with the ComicInfo.xml save. No archive changes occur until you save the metadata.</small>
            </div>
            <footer className="modal-footer"><span>{replacementCover ? "Replacement ready to save" : "No replacement selected"}</span></footer>
          </section>
        </div>
      )}
      <div className="edit-demo-footer">
        <span>{hasChanges ? changedFields.length + (pagesTouched ? 1 : 0) + (replacementCover ? 1 : 0) + " unsaved change group(s)" : "No unsaved changes"}</span>
      </div>
      {deleteXmlConfirmationOpen && (
        <ConfirmDialog
          title="Permanently delete ComicInfo.xml?"
          description="This immediately removes the embedded ComicInfo.xml file, including all metadata and page tags, and discards any unsaved editor changes. Comic images and other archive files are preserved. This cannot be undone."
          role="alertdialog"
          actions={[
            { label: "Cancel", variant: "secondary", onClick: () => setDeleteXmlConfirmationOpen(false) },
            { label: "Permanently Delete XML", variant: "danger", onClick: async () => { setDeleteXmlConfirmationOpen(false); await deleteComicInfoXml(); } },
          ]}
          onClose={() => setDeleteXmlConfirmationOpen(false)}
        />
      )}
    </section>
  );
}
