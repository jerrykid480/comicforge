import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Check, ChevronDown, ChevronLeft, ChevronUp, Copy, Eraser, GripVertical, Image, ImagePlus, Pencil, Save, Tag, Trash2, Undo2, X } from "lucide-react";
import { useMetadataFieldContract } from "./shared/metadataContract";
import { normalizeProductNotes } from "./shared/productProvenance";
import { comicMetadataValuesEqual, reorderComicPages, type ComicRecordComparisonResult } from "./shared/comicRecord";
import type { ComicInspection as Inspection, ComicMetadata } from "./shared/comicTypes";
import ConfirmDialog from "./ConfirmDialog";
import { useActivity } from "./activity/ActivityContext";

export type ComicPage = {
  image: number;
  type?: string;
  double_page?: boolean | null;
  bookmark?: string;
  key?: string;
  image_size?: number;
  image_width?: number;
  image_height?: number;
};

type Props = {
  path: string;
  productName: string;
  archiveType: string;
  metadata: ComicMetadata;
  originalMetadata: ComicMetadata;
  metadataSource: string | null;
  pageNames: string[];
  coverEntry?: string | null;
  proposedMetadata?: Record<string, string> | null;
  selectedProposalFields?: string[] | null;
  onProposalSelectionChange?: (fields: string[]) => void;
  seriesYear?: string | null;
  matchedSeriesYear?: string | null;
  saveRequest?: number;
  tagsActionRequest?: { id: number; action: "clear" | "delete" | "reject" } | null;
  issueTitleSearchControl?: ReactNode;
  replacementCover: File | null;
  comparison: ComicRecordComparisonResult;
  onEdit: (updates: Record<string, unknown>, seriesYear?: string | null) => void;
  onCoverReplacementChange: (file: File | null) => void;
  onSave: () => Promise<{ payload: any; coverReplaced: boolean }>;
  onSaved: (inspection: Inspection, savedPath?: string, coverReplaced?: boolean) => void | Promise<void>;
  onOperationBusyChange?: (operationId: string, busy: boolean) => void;
};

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
export default function MetadataEditor({ path, productName, archiveType, metadata, originalMetadata, metadataSource, pageNames, coverEntry, proposedMetadata, selectedProposalFields: selectedProposalFieldsProp, onProposalSelectionChange, seriesYear, matchedSeriesYear, replacementCover, comparison, saveRequest = 0, tagsActionRequest = null, issueTitleSearchControl, onEdit, onCoverReplacementChange, onSave, onSaved, onOperationBusyChange }: Props) {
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
  const initialPages = useMemo(
    () => Array.isArray(metadata?.pages) ? metadata.pages as ComicPage[] : [],
    [metadata?.pages],
  );
  const editableFields = (metadataContract?.fields ?? []).filter((field) => field.editable).map((field) => field.field);
  const draft = Object.fromEntries(editableFields.map((field) => [field, String(metadata?.[field] ?? "")]));
  const pages = initialPages;
  const markedDoublePageCount = pages.filter((page) => page.double_page === true).length;
  const displayPages = useMemo(
    () => pages.map((page, archiveIndex) => ({ page, archiveIndex }))
      .sort((left, right) => left.page.image - right.page.image),
    [pages],
  );
  const pagesTouched = comparison.pagesChanged;
  const [activeTab, setActiveTab] = useState<Tab>("Issue");
  const [pagesWorkspaceOpen, setPagesWorkspaceOpen] = useState(false);
  const [pageLightboxArchiveIndex, setPageLightboxArchiveIndex] = useState<number | null>(null);
  const [doublePageDetectionBusy, setDoublePageDetectionBusy] = useState(false);
  const [doublePageDetectionStatus, setDoublePageDetectionStatus] = useState<string | null>(null);
  const [doublePageDetectionError, setDoublePageDetectionError] = useState<string | null>(null);
  const draggedArchiveIndexRef = useRef<number | null>(null);
  const [tagsMenuOpen, setTagsMenuOpen] = useState(false);
  const [officialSeriesEditorOpen, setOfficialSeriesEditorOpen] = useState(false);
  const [officialIssueEditorOpen, setOfficialIssueEditorOpen] = useState(false);
  const [selectedProposalFields, setSelectedProposalFields] = useState<Set<string>>(() => new Set(
    selectedProposalFieldsProp ?? Object.entries(proposedMetadata ?? {}).filter(([, value]) => value.trim()).map(([field]) => field),
  ));
  const [replacementPreviewUrl, setReplacementPreviewUrl] = useState<string | null>(null);
  const [replaceCoverOpen, setReplaceCoverOpen] = useState(false);
  const [coverDragActive, setCoverDragActive] = useState(false);
  const [coverSelectionError, setCoverSelectionError] = useState<string | null>(null);
  const coverFileInputRef = useRef<HTMLInputElement>(null);
  const replaceCoverTriggerRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const proposedEntries = Object.entries(proposedMetadata ?? {}).filter(([, value]) => value.trim());
    setSelectedProposalFields(new Set(selectedProposalFieldsProp ?? proposedEntries.map(([field]) => field)));
  }, [path, proposedMetadata, selectedProposalFieldsProp]);
  const previousProposedMetadataRef = useRef<Record<string, string> | null | undefined>(undefined);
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
    const updates = Object.fromEntries(proposedEntries.filter(([field]) => selectedFields.has(field)));
    if (Object.keys(updates).length) onEdit(updates, matchedSeriesYear ?? seriesYear ?? null);
  }, [path, proposedMetadata, selectedProposalFieldsProp]);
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
    onCoverReplacementChange(file);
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

  const convertingCbr = archiveType.toLowerCase() === "cbr";
  const changedFields = comparison.changedFields;
  const hasChanges = comparison.hasPendingChanges;
  const tabHasChanges = (tab: Tab) => {
    if (tab === "Technical & Pages" && (pagesTouched || comparison.hasCoverReplacement)) return true;
    const fields = [
      ...(groups[tab] ?? []).map(({ field }) => field),
      ...(tab === "Issue" ? ["official_series", "official_issue"] : []),
      ...(tab === "Technical & Pages" ? ["page_count"] : []),
    ];
    return fields.some((field) => changedFields.includes(field));
  };
  const updateField = (field: string, value: string) => {
    onEdit({ [field]: value });
  };

  const valueClass = (field: string) => {
    if (comparison.newFields.includes(field)) return "metadata-value-new";
    if (changedFields.includes(field)) return "metadata-value-replaced";
    return String(draft[field] ?? "") ? "metadata-value-existing" : "";
  };

  const hasProposal = (field: string) => {
    const proposed = proposedMetadata?.[field];
    if (!proposed?.trim()) return false;
    if (field === "notes") {
      return normalizeProductNotes(proposed, productName)
        !== normalizeProductNotes(originalMetadata?.[field], productName);
    }
    return !comicMetadataValuesEqual(field, proposed, originalMetadata?.[field], productName);
  };

  function toggleProposal(field: string, checked: boolean) {
    const next = new Set(selectedProposalFields);
    if (checked) next.add(field);
    else next.delete(field);
    setSelectedProposalFields(next);
    onProposalSelectionChange?.([...next]);
    onEdit(
      {
        [field]: checked
          ? String(proposedMetadata?.[field] ?? "")
          : String(originalMetadata?.[field] ?? ""),
      },
      checked
        ? (matchedSeriesYear ?? seriesYear ?? null)
        : next.size === 0
          ? (originalMetadata?.series_year == null ? null : String(originalMetadata.series_year))
          : undefined,
    );
  }

  async function saveMetadata() {
    if (!hasChanges || saving) return;
    setSaving(true);
    onOperationBusyChange?.("metadata-save", true);
    const activityId = startActivity(replacementCover ? "Save ComicInfo.xml + Replace Cover" : "Save ComicInfo.xml", "");
    setError(null);
    try {
      const saved = await onSave();
      const payload = saved.payload ?? {};
      const actionLabel = saved.coverReplaced ? "Cover replaced · XML saved" : payload.xml_action === "created" ? "XML created" : "XML updated";
      finishActivity(
        activityId,
        "success",
        actionLabel,
        `File: ${payload.path ?? path} · ${formatArchiveWriteMethod(payload)}`,
      );
      setActiveTab("Issue");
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
    setSelectedProposalFields(new Set());
    onProposalSelectionChange?.([]);
    const updates = Object.fromEntries(Object.values(groups).flat().map(({ field }) => [field, ""]));
    updates.official_series = "";
    updates.official_issue = "";
    onEdit(updates);
    setError(null);
  }

  function discardChanges() {
    if (saving) return;
    const updates: Record<string, unknown> = Object.fromEntries(editableFields.map((field) => [field, originalMetadata?.[field] ?? ""]));
    updates.pages = originalMetadata?.pages ?? null;
    onEdit(updates, originalMetadata?.series_year == null ? null : String(originalMetadata.series_year));
    onCoverReplacementChange(null);
    setSelectedProposalFields(new Set());
    onProposalSelectionChange?.([]);
    setError(null);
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
      onCoverReplacementChange(null);
      await onSaved(payload.inspection as Inspection, payload.path as string | undefined);
      setSelectedProposalFields(new Set());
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

  function updatePage(archiveIndex: number, patch: Partial<ComicPage>) {
    onEdit({ pages: pages.map((page, index) => index === archiveIndex ? { ...page, ...patch } : page) });
  }

  function reorderPages(sourceArchiveIndex: number, targetArchiveIndex: number) {
    const next = reorderComicPages(pages, sourceArchiveIndex, targetArchiveIndex);
    if (next !== pages) onEdit({ pages: next });
  }

  function movePage(archiveIndex: number, direction: -1 | 1) {
    const index = displayPages.findIndex((item) => item.archiveIndex === archiveIndex);
    const target = index + direction;
    if (index < 0 || target < 0 || target >= displayPages.length) return;
    reorderPages(archiveIndex, displayPages[target].archiveIndex);
  }

  async function autoDetectDoublePages() {
    if (doublePageDetectionBusy || saving || pages.length === 0) return;
    setDoublePageDetectionBusy(true);
    setDoublePageDetectionStatus(null);
    setDoublePageDetectionError(null);
    try {
      const response = await fetch("/api/comics/detect-double-pages", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path }),
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : "Unable to detect double-page images.");
      }

      const scannedPages = Array.isArray(result.pages) ? result.pages : [];
      const scannedByArchiveIndex = new Map<number, any>();
      for (const scannedPage of scannedPages) {
        if (Number.isInteger(scannedPage.archive_index)
          && scannedPage.archive_index >= 0
          && scannedPage.archive_index < pages.length) {
          scannedByArchiveIndex.set(scannedPage.archive_index, scannedPage);
        }
      }

      let changed = false;
      let newlyDetectedCount = 0;
      const nextPages = pages.map((page, archiveIndex) => {
        const scannedPage = scannedByArchiveIndex.get(archiveIndex);
        if (!scannedPage) return page;
        if (scannedPage.double_page === true && page.double_page !== true) newlyDetectedCount += 1;
        const nextPage = {
          ...page,
          image_size: Number.isInteger(scannedPage.image_size) ? scannedPage.image_size : page.image_size,
          image_width: Number.isInteger(scannedPage.image_width) ? scannedPage.image_width : page.image_width,
          image_height: Number.isInteger(scannedPage.image_height) ? scannedPage.image_height : page.image_height,
          double_page: page.double_page === true || scannedPage.double_page === true,
        };
        if (
          nextPage.image_size !== page.image_size
          || nextPage.image_width !== page.image_width
          || nextPage.image_height !== page.image_height
          || nextPage.double_page !== page.double_page
        ) changed = true;
        return nextPage;
      });

      if (changed) onEdit({ pages: nextPages });
      const skippedCount = Number.isInteger(result.skipped_count) ? result.skipped_count : 0;
      const scannedCount = Number.isInteger(result.scanned_count) ? result.scanned_count : scannedPages.length;
      setDoublePageDetectionStatus(
        `Scanned ${scannedCount} page(s). Newly detected ${newlyDetectedCount} double-page spread(s).${skippedCount ? ` ${skippedCount} image(s) could not be analyzed.` : ""}`,
      );
    } catch (error) {
      setDoublePageDetectionError(error instanceof Error ? error.message : "Unable to detect double-page images.");
    } finally {
      setDoublePageDetectionBusy(false);
    }
  }

  if (metadataContractError) return <p className="error-message" role="alert">{metadataContractError}</p>;
  if (!metadataContract) return <p className="muted" role="status">Loading metadata field definitions...</p>;

  if (pagesWorkspaceOpen) {
    return (
      <section className="metadata-editor metadata-pages-editor" aria-label="Pages workspace">
        <div className="metadata-pages-workspace">
          <header className="metadata-pages-toolbar">
            <button type="button" className="secondary-button" onClick={() => setPagesWorkspaceOpen(false)}>
              <ChevronLeft size={16} /> Back to Edit
            </button>
            <div>
              <h3>Pages</h3>
              <span>{pages.length} page{pages.length === 1 ? "" : "s"} · {pageNames.length} archive image{pageNames.length === 1 ? "" : "s"}</span>
              <span className="metadata-pages-double-page-count">{markedDoublePageCount} double-page spread{markedDoublePageCount === 1 ? "" : "s"} marked</span>
              {doublePageDetectionStatus && <span className="metadata-pages-scan-status" role="status">{doublePageDetectionStatus}</span>}
            </div>
            <button type="button" className="secondary-button" disabled={saving || doublePageDetectionBusy || pages.length === 0} onClick={autoDetectDoublePages}>
              <Image size={15} /> {doublePageDetectionBusy ? "Detecting..." : "Auto Detect Double Pages"}
            </button>
          </header>
          <p className="metadata-pages-help">Drag rows to change reading order, or use the arrows. Archive image identity stays fixed when pages are reordered.</p>
          {doublePageDetectionBusy && <p className="metadata-pages-scan-status" role="status">Analyzing archive page dimensions...</p>}
          {doublePageDetectionError && <p className="error-message" role="alert">{doublePageDetectionError}</p>}
          {pages.length ? (
            <div className="metadata-pages-list" aria-label="Comic page list">
              {displayPages.map(({ page, archiveIndex }, index) => {
                const pageType = page.type || "Story";
                return (
                  <article
                    className="metadata-pages-row"
                    key={archiveIndex}
                    draggable={!saving && !doublePageDetectionBusy}
                    onDragStart={(event) => {
                      draggedArchiveIndexRef.current = archiveIndex;
                      event.dataTransfer.effectAllowed = "move";
                      event.dataTransfer.setData("text/plain", String(archiveIndex));
                    }}
                    onDragOver={(event) => { event.preventDefault(); event.dataTransfer.dropEffect = "move"; }}
                    onDrop={(event) => {
                      event.preventDefault();
                      const transferValue = event.dataTransfer.getData("text/plain");
                      const source = draggedArchiveIndexRef.current ?? (transferValue.trim() ? Number(transferValue) : Number.NaN);
                      if (Number.isInteger(source)) reorderPages(source, archiveIndex);
                      draggedArchiveIndexRef.current = null;
                    }}
                    onDragEnd={() => { draggedArchiveIndexRef.current = null; }}
                  >
                    <div className="metadata-pages-drag-handle" aria-hidden="true" title="Drag to reorder"><GripVertical size={18} /></div>
                    <button
                      type="button"
                      className="metadata-pages-thumbnail"
                      aria-label={"Enlarge preview for page " + (index + 1)}
                      onClick={() => setPageLightboxArchiveIndex(archiveIndex)}
                    >
                      <span className="metadata-pages-thumbnail-fallback"><Image size={23} /><span>Preview</span></span>
                      <img
                        src={"/api/comics/page-preview?path=" + encodeURIComponent(path) + "&page_index=" + archiveIndex}
                        alt={"Page " + (index + 1) + " preview"}
                        loading="lazy"
                        decoding="async"
                        onError={(event) => { event.currentTarget.style.display = "none"; }}
                      />
                    </button>
                    <div className="metadata-pages-row-fields">
                      <div className="metadata-pages-row-title">
                        <strong>Page {index + 1}</strong>
                        <small>Archive image {archiveIndex + 1}</small>
                      </div>
                      <label className="metadata-pages-field">
                        <span>Type</span>
                        <select aria-label={"Type for page " + (index + 1)} value={pageType} disabled={saving || doublePageDetectionBusy} onChange={(event) => updatePage(archiveIndex, { type: event.target.value })}>
                          {!pageTypes.includes(pageType) && <option value={pageType}>{pageType}</option>}
                          {pageTypes.map((type) => <option key={type} value={type}>{type}</option>)}
                        </select>
                      </label>
                      <label className="metadata-pages-field">
                        <span>Bookmark</span>
                        <input aria-label={"Bookmark for page " + (index + 1)} value={page.bookmark ?? ""} placeholder="Optional" disabled={saving || doublePageDetectionBusy} onChange={(event) => updatePage(archiveIndex, { bookmark: event.target.value })} />
                      </label>
                      <label className="metadata-pages-double">
                        <input type="checkbox" checked={page.double_page === true} disabled={saving || doublePageDetectionBusy} aria-label={"Double page for page " + (index + 1)} onChange={(event) => updatePage(archiveIndex, { double_page: event.target.checked })} />
                        <span>Double page</span>
                      </label>
                    </div>
                    <div className="metadata-pages-order" aria-label={"Reorder page " + (index + 1)}>
                      <button type="button" className="icon-button" aria-label={"Move page " + (index + 1) + " up"} title="Move up" disabled={saving || doublePageDetectionBusy || index === 0} onClick={() => movePage(archiveIndex, -1)}><ChevronUp size={18} /></button>
                      <button type="button" className="icon-button" aria-label={"Move page " + (index + 1) + " down"} title="Move down" disabled={saving || doublePageDetectionBusy || index === pages.length - 1} onClick={() => movePage(archiveIndex, 1)}><ChevronDown size={18} /></button>
                    </div>
                  </article>
                );
              })}
            </div>
          ) : (
            <div className="metadata-pages-empty"><Image size={28} /><strong>No archive images found</strong><span>This comic does not contain any supported page images.</span></div>
          )}
        </div>
        {pageLightboxArchiveIndex !== null && (
          <div
            className="cover-lightbox-backdrop"
            role="presentation"
            onClick={(event) => { if (event.target === event.currentTarget) setPageLightboxArchiveIndex(null); }}
          >
            <section
              className="cover-lightbox"
              role="dialog"
              aria-modal="true"
              aria-label={"Enlarged page preview for archive image " + (pageLightboxArchiveIndex + 1)}
              onClick={(event) => { if (event.target === event.currentTarget) setPageLightboxArchiveIndex(null); }}
            >
              <button type="button" className="icon-button cover-lightbox-close" aria-label="Close enlarged page preview" onClick={() => setPageLightboxArchiveIndex(null)}><X size={21} /></button>
              <img
                src={"/api/comics/page-lightbox?path=" + encodeURIComponent(path) + "&page_index=" + pageLightboxArchiveIndex}
                alt={"Enlarged page preview for archive image " + (pageLightboxArchiveIndex + 1)}
              />
            </section>
          </div>
        )}
      </section>
    );
  }

  return (
    <section className="metadata-editor" aria-label="ComicInfo metadata editor">
      <div className="metadata-editor-toolbar">
        <div>
          <h3>Edit ComicInfo.xml</h3>
          <span>{metadataSource === "Filename" ? "Filename-derived suggestions, review before saving" : metadata ? "Loaded embedded metadata" : "New metadata"} · ComicInfo schema v2.0</span>
        </div>
      </div>
      {error && <p className="error-message" role="alert">{error}</p>}
      <nav className="metadata-editor-tabs" aria-label="Metadata sections">
        {tabs.map((tab) => <button key={tab} className={activeTab === tab ? "active" : ""} onClick={() => setActiveTab(tab)}>
          {tab}{tabHasChanges(tab) && <span className="metadata-tab-change-dot" aria-label="Contains unsaved changes" title="Contains unsaved changes" />}
        </button>)}
      </nav>
      {activeTab !== "Technical & Pages" ? (
        <div className="metadata-editor-fields">
          {(groups[activeTab] ?? []).map(({ field, label, multiline, control, options = [] }) => (
            <div className={multiline ? "metadata-editor-field wide" : "metadata-editor-field"} key={field}>
              <div className="metadata-field-label">
                <span className="metadata-field-name"><label id={`metadata-label-${field}`} htmlFor={`metadata-field-${field}`}>{label}</label>{field === "title" && issueTitleSearchControl}{field === "series" && <><span className="comicvine-search-preference metadata-title-search-preference"><button type="button" className={`comicvine-search-preference-trigger ${valueClass("official_series")}`} aria-label="Edit official series name" aria-expanded={officialSeriesEditorOpen} title="Edit official series name" onClick={() => setOfficialSeriesEditorOpen((open) => !open)}><Pencil size={12} /></button></span>{officialSeriesEditorOpen && <button type="button" className="metadata-official-series-copy" aria-label="Copy Series into Official series name" title="Copy Series into Official series name" disabled={!String(draft.series ?? "").trim()} onClick={() => updateField("official_series", draft.series ?? "")}><Copy size={15} /></button>}</>}
                {field === "issue_number" && <><span className="comicvine-search-preference metadata-title-search-preference"><button type="button" className={`comicvine-search-preference-trigger ${valueClass("official_issue")}`} aria-label="Edit official issue number" aria-expanded={officialIssueEditorOpen} title="Edit official issue number" onClick={() => setOfficialIssueEditorOpen((open) => !open)}><Pencil size={12} /></button></span>{officialIssueEditorOpen && <button type="button" className="metadata-official-series-copy" aria-label="Copy Issue number into Official issue number" title="Copy Issue number into Official issue number" disabled={!String(draft.issue_number ?? "").trim()} onClick={() => updateField("official_issue", draft.issue_number ?? "")}><Copy size={15} /></button>}</>}</span>
                {hasProposal(field) && <label className="metadata-proposal-toggle"><input type="checkbox" checked={selectedProposalFields.has(field)} onChange={(event) => toggleProposal(field, event.target.checked)} /> Use match</label>}
              </div>
              {multiline
                ? field === "summary"
                  ? <div
                      id={`metadata-field-${field}`}
                      className={`metadata-summary-editor ${valueClass(field)}`}
                      role="textbox"
                      aria-labelledby={`metadata-label-${field}`}
                      aria-multiline="true"
                      contentEditable
                      suppressContentEditableWarning
                      dangerouslySetInnerHTML={{ __html: sanitizeSummaryHtml(draft.summary ?? "") }}
                      onInput={(event) => updateField("summary", sanitizeSummaryHtml(event.currentTarget.innerHTML))}
                      style={{ minHeight: 112, padding: "10px 12px", border: "1px solid var(--border-color, #555)", borderRadius: 6, overflowY: "auto", lineHeight: 1.5 }}
                    />
                  : <textarea id={`metadata-field-${field}`} className={valueClass(field)} rows={field === "review" || field === "notes" ? 4 : 2} value={draft[field] ?? ""} onChange={(event) => updateField(field, event.target.value)} />
                : control === "select"
                  ? <select id={`metadata-field-${field}`} className={valueClass(field)} value={draft[field] ?? ""} onChange={(event) => updateField(field, event.target.value)}>
                      <option value="">Not set</option>
                      {draft[field] && !options.includes(draft[field]) && <option value={draft[field]}>{draft[field]} (existing value)</option>}
                      {options.map((option) => <option key={option} value={option}>{option}</option>)}
                    </select>
                  : <input id={`metadata-field-${field}`} className={valueClass(field)} value={draft[field] ?? ""} onChange={(event) => updateField(field, event.target.value)} />}
              {field === "series" && officialSeriesEditorOpen && <div className="metadata-editor-field metadata-official-series-editor"><div className="metadata-official-series-heading"><label htmlFor="metadata-field-official-series">Official series name</label>{hasProposal("official_series") && <label className="metadata-proposal-toggle"><input type="checkbox" checked={selectedProposalFields.has("official_series")} onChange={(event) => toggleProposal("official_series", event.target.checked)} /> Use match</label>}</div><input id="metadata-field-official-series" className={valueClass("official_series")} value={draft.official_series ?? ""} placeholder="Leave blank to search using Series" onChange={(event) => updateField("official_series", event.target.value)} /></div>}
              {field === "issue_number" && officialIssueEditorOpen && <div className="metadata-editor-field metadata-official-series-editor"><div className="metadata-official-series-heading"><label htmlFor="metadata-field-official-issue">Official issue number</label>{hasProposal("official_issue") && <label className="metadata-proposal-toggle"><input type="checkbox" checked={selectedProposalFields.has("official_issue")} onChange={(event) => toggleProposal("official_issue", event.target.checked)} /> Use match</label>}</div><input id="metadata-field-official-issue" className={valueClass("official_issue")} value={draft.official_issue ?? ""} placeholder="Leave blank to search using Issue number" onChange={(event) => updateField("official_issue", event.target.value)} /></div>}
            </div>
          ))}
        </div>
      ) : (
        <div className="metadata-technical">
          <div className={replacementCover ? "metadata-cover-action has-replacement" : "metadata-cover-action"}>
            <div><strong>Front cover</strong><span>{replacementCover ? `Replacement selected: ${replacementCover.name}` : "The current cover stays unchanged unless you choose a replacement."}</span></div>
            <button ref={replaceCoverTriggerRef} type="button" className="secondary-button" disabled={saving} onClick={() => setReplaceCoverOpen(true)}><ImagePlus size={15} /> Replace Cover</button>
          </div>
          <div className="metadata-editor-fields">
            <label className="metadata-editor-field"><span className="metadata-field-label">Black and white{hasProposal("black_and_white") && <span className="metadata-proposal-toggle"><input type="checkbox" checked={selectedProposalFields.has("black_and_white")} onChange={(event) => toggleProposal("black_and_white", event.target.checked)} /> Use match</span>}</span><select className={valueClass("black_and_white")} value={draft.black_and_white ?? String(metadata?.black_and_white ?? "Unknown")} onChange={(event) => updateField("black_and_white", event.target.value)}><option value="">Not set</option>{(fieldDefinitions.black_and_white?.options ?? []).map((value) => <option key={value}>{value}</option>)}</select></label>
            <label className="metadata-editor-field"><span className="metadata-field-label">Manga{hasProposal("manga") && <span className="metadata-proposal-toggle"><input type="checkbox" checked={selectedProposalFields.has("manga")} onChange={(event) => toggleProposal("manga", event.target.checked)} /> Use match</span>}</span><select className={valueClass("manga")} value={draft.manga ?? String(metadata?.manga ?? "Unknown")} onChange={(event) => updateField("manga", event.target.value)}><option value="">Not set</option>{(fieldDefinitions.manga?.options ?? []).map((value) => <option key={value}>{value}</option>)}</select></label>

            <label className="metadata-editor-field wide"><span className="metadata-field-label">Scan information{hasProposal("scan_information") && <span className="metadata-proposal-toggle"><input type="checkbox" checked={selectedProposalFields.has("scan_information")} onChange={(event) => toggleProposal("scan_information", event.target.checked)} /> Use match</span>}</span><textarea className={valueClass("scan_information")} rows={3} value={draft.scan_information ?? String(metadata?.scan_information ?? "")} onChange={(event) => updateField("scan_information", event.target.value)} /></label>
          </div>
          <div className="metadata-pages-heading">
            <div><strong>Page metadata</strong><span>{pages.length} page record(s)</span></div>
            <button type="button" className="secondary-button" disabled={saving || pages.length === 0} onClick={() => setPagesWorkspaceOpen(true)}>
              <Image size={15} /> Open Pages workspace
            </button>
          </div>
          <p className="muted">Manage page order, type, bookmark, and double-page flags in the Pages workspace.</p>
        </div>
      )}

      {replaceCoverOpen && (
        <div className="modal-backdrop replace-cover-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setReplaceCoverOpen(false); }}>
          <section className="detail-modal replace-cover-modal" role="dialog" aria-modal="true" aria-labelledby="replace-cover-title" onMouseDown={(event) => event.stopPropagation()}>
            <header className="modal-header">
              <div><h2 id="replace-cover-title">Replace Cover</h2><p className="modal-subtitle">Choose an image to use as this comic's front cover. The existing archive filename and page position will be retained.</p></div>
              <button type="button" className="icon-button" aria-label="Close Replace Cover" onClick={() => setReplaceCoverOpen(false)}><X size={18} /></button>
            </header>
            <div className="modal-content replace-cover-content">
              <div className="metadata-cover-pair">
                <div><span>Current cover · {coverEntry ?? "Not identified"}</span><img src={"/api/comics/cover-preview?path=" + encodeURIComponent(path)} alt="Current comic cover" /></div>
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
              {replacementCover && <div className="replace-cover-selected"><span>Selected: {replacementCover.name}</span><button type="button" className="secondary-button" disabled={saving} onClick={() => onCoverReplacementChange(null)}>Remove pending replacement</button></div>}
              <small className="replace-cover-safety">The replacement is staged with the ComicInfo.xml save. No archive changes occur until you save the metadata.</small>
            </div>
            <footer className="modal-footer"><span>{replacementCover ? "Replacement ready to save" : "No replacement selected"}</span></footer>
          </section>
        </div>
      )}
      <div className="metadata-editor-footer">
        <span>{hasChanges ? changedFields.length + (pagesTouched ? 1 : 0) + (comparison.hasCoverReplacement ? 1 : 0) + " unsaved change group(s)" : "No unsaved changes"}</span>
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
