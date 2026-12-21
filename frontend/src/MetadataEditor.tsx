import { useEffect, useMemo, useState } from "react";
import { Check, Save, Trash2 } from "lucide-react";

type ComicPage = {
  image: number;
  type?: string;
  double_page?: boolean | null;
  bookmark?: string;
  key?: string;
  image_size?: number;
  image_width?: number;
  image_height?: number;
};

type ComicMetadata = Record<string, any> | null;
type Inspection = {
  filename: string;
  archive_type: string;
  valid: boolean;
  entry_count: number;
  page_count: number;
  cover_entry: string | null;
  file_size_bytes: number;
  metadata_source: string | null;
  metadata: ComicMetadata;
  pages: string[];
};

type Props = {
  path: string;
  archiveType: string;
  metadata: ComicMetadata;
  metadataSource: string | null;
  pageNames: string[];
  proposedMetadata?: Record<string, string> | null;
  seriesYear?: string | null;
  onSaved: (inspection: Inspection, savedPath?: string) => void;
};

const tabs = ["Issue", "Credits", "Story & Content", "Technical & Pages", "Notes & Sources"] as const;
type Tab = typeof tabs[number];

const groups: Record<Exclude<Tab, "Technical & Pages">, { field: string; label: string; multiline?: boolean }[]> = {
  "Issue": [
    { field: "series", label: "Series" }, { field: "issue_number", label: "Issue number" },
    { field: "title", label: "Issue title" }, { field: "volume", label: "Volume" },
    { field: "count", label: "Series issue count" }, { field: "publisher", label: "Publisher" },
    { field: "imprint", label: "Imprint" }, { field: "year", label: "Year" },
    { field: "month", label: "Month" }, { field: "day", label: "Day" },
    { field: "format", label: "Format" },
    { field: "language", label: "Language (ISO)" }, { field: "age_rating", label: "Age rating" },
    { field: "alternate_series", label: "Alternate series" }, { field: "alternate_number", label: "Alternate number" },
    { field: "alternate_count", label: "Alternate count" },
  ],
  "Credits": [
    { field: "writer", label: "Writer" }, { field: "penciller", label: "Penciller" },
    { field: "inker", label: "Inker" }, { field: "colorist", label: "Colorist" },
    { field: "letterer", label: "Letterer" }, { field: "cover_artist", label: "Cover artist" },
    { field: "editor", label: "Editor" },
  ],
  "Story & Content": [
    { field: "summary", label: "Summary", multiline: true }, { field: "genre", label: "Genre" },
    { field: "characters", label: "Characters" }, { field: "teams", label: "Teams" },
    { field: "locations", label: "Locations" }, { field: "story_arc", label: "Story arc" },
    { field: "series_group", label: "Series group" }, { field: "main_character_or_team", label: "Main character or team" },
    { field: "review", label: "Review", multiline: true },
  ],
  "Notes & Sources": [
    { field: "notes", label: "Notes", multiline: true }, { field: "web", label: "Web URL" },
    { field: "community_rating", label: "Community rating (0 to 5)" },
  ],
};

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

const pageTypes = ["FrontCover", "InnerCover", "Roundup", "Story", "Advertisement", "Editorial", "Letters", "Preview", "BackCover", "Other", "Deleted"];
const formatOptions = ["Annual", "Anthology", "Crossover", "Director's Cut", "Graphic Novel", "Hard Cover", "Manga", "One-Shot", "Prestige", "Series", "Trade Paperback", "Webcomic"];

function normalizePages(metadata: ComicMetadata, pageNames: string[]): ComicPage[] {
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

function normalizeNotesForChangeDetection(value: unknown): string {
  return String(value ?? "").replace(
    /(Tagged\s+with\s+ComicSmith\s+)\S+(\s+using info from Comic Vine on\s+)\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}/gi,
    "$1<version>$2<timestamp>"
  );
}

export default function MetadataEditor({ path, archiveType, metadata, metadataSource, pageNames, proposedMetadata, seriesYear, onSaved }: Props) {
  const initialPages = useMemo(() => normalizePages(metadata, pageNames), [metadata, pageNames]);
  const [activeTab, setActiveTab] = useState<Tab>("Issue");
  const [selectedProposalFields, setSelectedProposalFields] = useState<Set<string>>(() => new Set());
  const [draft, setDraft] = useState<Record<string, string>>(() => {
    const fields = [...Object.values(groups).flat().map((item) => item.field), "black_and_white", "manga", "scan_information"];
    return Object.fromEntries(fields.map((field) => [field, String(metadata?.[field] ?? "")]));
  });
  useEffect(() => {
    if (!proposedMetadata) return;
    const proposedEntries = Object.entries(proposedMetadata).filter(([, value]) => value.trim());
    setSelectedProposalFields(new Set(proposedEntries.map(([field]) => field)));
    setDraft((current) => {
      const next = { ...current };
      for (const [field, value] of proposedEntries) next[field] = value;
      return next;
    });
  }, [proposedMetadata]);
  const [pages, setPages] = useState<ComicPage[]>(initialPages);
  const [pagesTouched, setPagesTouched] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const convertingCbr = archiveType.toLowerCase() === "cbr";
  const changedFields = Object.entries(draft).filter(([field, value]) => field === "notes"
    ? normalizeNotesForChangeDetection(value) !== normalizeNotesForChangeDetection(metadata?.[field])
    : value !== String(metadata?.[field] ?? ""));
  // Filename-derived suggestions are valid metadata candidates and can be saved
  // immediately, while remaining visually marked as new until written.
  const filenameHasValues = metadataSource === "Filename" && Object.values(draft).some((value) => value.trim());
  const hasChanges = changedFields.length > 0 || pagesTouched || filenameHasValues;
  const updateField = (field: string, value: string) => {
    setDraft((current) => ({ ...current, [field]: value }));
  };

  const valueClass = (field: string) => {
    const value = String(draft[field] ?? "");
    if (!value) return "";
    if (metadataSource === "Filename") return "metadata-value-new";
    if (value === String(metadata?.[field] ?? "")) return "metadata-value-existing";
    return String(metadata?.[field] ?? "").trim() ? "metadata-value-replaced" : "metadata-value-new";
  };

  const hasProposal = (field: string) => {
    const proposed = proposedMetadata?.[field];
    return Boolean(proposed?.trim() && proposed !== String(metadata?.[field] ?? ""));
  };

  function toggleProposal(field: string, checked: boolean) {
    setSelectedProposalFields((current) => {
      const next = new Set(current);
      if (checked) next.add(field);
      else next.delete(field);
      return next;
    });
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
    setError(null);
    const updates: Record<string, unknown> = metadataSource === "Filename"
      ? Object.fromEntries(Object.entries(draft).filter(([, value]) => value.trim()))
      : Object.fromEntries(changedFields.map(([field, value]) => [field, value]));
    if (pagesTouched) updates.pages = pages;
    try {
      const response = await fetch("/api/comics/save-metadata", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path, updates, series_year: seriesYear ?? null }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Unable to save ComicInfo metadata.");
      onSaved(payload.inspection as Inspection, payload.path as string | undefined);
        setActiveTab("Issue");
      setPagesTouched(false);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to save ComicInfo metadata.");
    } finally {
      setSaving(false);
    }
  }

  function clearAllTags() {
    if (saving) return;
    const confirmed = window.confirm(
      "Clear all ComicInfo tags for this comic? This clears every editable metadata field and page-level tag in the editor. The archive comic images are not affected. Nothing is written until you click Save metadata."
    );
    if (!confirmed) return;
    setDraft((current) => Object.fromEntries(Object.keys(current).map((field) => [field, ""])));
    setSelectedProposalFields(new Set());
    setPages((current) => current.map((page) => ({ image: page.image })));
    setPagesTouched(true);
    setError(null);
  }

  function updatePage(index: number, patch: Partial<ComicPage>) {
    setPages((current) => current.map((page) => page.image === index ? { ...page, ...patch } : page));
    setPagesTouched(true);
  }

  return (
    <section className="metadata-editor" aria-label="ComicInfo metadata editor">
      <div className="metadata-editor-toolbar">
        <div>
          <h3>Edit ComicInfo.xml</h3>
          <span>{metadataSource === "Filename" ? "Filename-derived suggestions, review before saving" : metadata ? "Loaded embedded metadata" : "New metadata"} · ComicInfo schema v2.0</span>
        </div>
        <div className="metadata-editor-actions">
          <button className="secondary-button metadata-clear-button" onClick={clearAllTags} disabled={saving || (!Object.values(draft).some((value) => value.trim()) && !pages.some((page) => Object.keys(page).some((key) => key !== "image")) && !metadata?.gtin && !metadata?.story_arc_number)}>
            <Trash2 size={14} /> Clear all tags
          </button>
          <button className="primary-button" onClick={() => void saveMetadata()} disabled={!hasChanges || saving}>
            {saving ? "Saving..." : <><Save size={15} /> {convertingCbr ? "Save metadata / convert to CBZ" : "Save metadata"}</>}
          </button>
        </div>
      </div>
      {error && <p className="error-message" role="alert">{error}</p>}
      {proposedMetadata && <div className="metadata-source-legend" role="status"><span><i className="metadata-source-existing" /> Existing data</span><span><i className="metadata-source-new" /> New value</span><span><i className="metadata-source-replaced" /> Replacing existing value</span><small>Uncheck “Use match” beside any suggestion you want to keep out of the save.</small></div>}
      <nav className="metadata-editor-tabs" aria-label="Metadata sections">
        {tabs.map((tab) => <button key={tab} className={activeTab === tab ? "active" : ""} onClick={() => setActiveTab(tab)}>{tab}</button>)}
      </nav>
      {activeTab !== "Technical & Pages" ? (
        <div className="metadata-editor-fields">
          {groups[activeTab].map(({ field, label, multiline }) => (
            <label className={multiline ? "metadata-editor-field wide" : "metadata-editor-field"} key={field}>
              <span className="metadata-field-label">{label}{hasProposal(field) && <span className="metadata-proposal-toggle"><input type="checkbox" checked={selectedProposalFields.has(field)} onChange={(event) => toggleProposal(field, event.target.checked)} /> Use match</span>}</span>
              {multiline
                ? field === "summary"
                  ? <div
                      className={`metadata-summary-editor ${valueClass(field)}`}
                      role="textbox"
                      aria-label="Summary"
                      aria-multiline="true"
                      contentEditable
                      suppressContentEditableWarning
                      dangerouslySetInnerHTML={{ __html: sanitizeSummaryHtml(draft.summary ?? "") }}
                      onInput={(event) => updateField("summary", sanitizeSummaryHtml(event.currentTarget.innerHTML))}
                      style={{ minHeight: 112, padding: "10px 12px", border: "1px solid var(--border-color, #555)", borderRadius: 6, overflowY: "auto", lineHeight: 1.5 }}
                    />
                  : <textarea className={valueClass(field)} rows={field === "review" || field === "notes" ? 4 : 2} value={draft[field] ?? ""} onChange={(event) => updateField(field, event.target.value)} />
                : field === "format"
                  ? <select className={valueClass(field)} value={draft[field] ?? ""} onChange={(event) => updateField(field, event.target.value)}>
                      <option value="">Not set</option>
                      {draft.format && !formatOptions.includes(draft.format) && <option value={draft.format}>{draft.format} (existing value)</option>}
                      {formatOptions.map((format) => <option key={format} value={format}>{format}</option>)}
                    </select>
                  : <input className={valueClass(field)} value={draft[field] ?? ""} onChange={(event) => updateField(field, event.target.value)} />}
            </label>
          ))}
        </div>
      ) : (
        <div className="metadata-technical">
          <div className="metadata-editor-fields">
            <label className="metadata-editor-field"><span className="metadata-field-label">Black and white{hasProposal("black_and_white") && <span className="metadata-proposal-toggle"><input type="checkbox" checked={selectedProposalFields.has("black_and_white")} onChange={(event) => toggleProposal("black_and_white", event.target.checked)} /> Use match</span>}</span><select className={valueClass("black_and_white")} value={draft.black_and_white ?? String(metadata?.black_and_white ?? "Unknown")} onChange={(event) => updateField("black_and_white", event.target.value)}><option value="">Not set</option><option>Unknown</option><option>No</option><option>Yes</option></select></label>
            <label className="metadata-editor-field"><span className="metadata-field-label">Manga{hasProposal("manga") && <span className="metadata-proposal-toggle"><input type="checkbox" checked={selectedProposalFields.has("manga")} onChange={(event) => toggleProposal("manga", event.target.checked)} /> Use match</span>}</span><select className={valueClass("manga")} value={draft.manga ?? String(metadata?.manga ?? "Unknown")} onChange={(event) => updateField("manga", event.target.value)}><option value="">Not set</option><option>Unknown</option><option>No</option><option>Yes</option><option>YesAndRightToLeft</option></select></label>
            <label className="metadata-editor-field wide"><span className="metadata-field-label">Scan information{hasProposal("scan_information") && <span className="metadata-proposal-toggle"><input type="checkbox" checked={selectedProposalFields.has("scan_information")} onChange={(event) => toggleProposal("scan_information", event.target.checked)} /> Use match</span>}</span><textarea className={valueClass("scan_information")} rows={3} value={draft.scan_information ?? String(metadata?.scan_information ?? "")} onChange={(event) => updateField("scan_information", event.target.value)} /></label>
          </div>
          <div className="metadata-pages-heading"><div><strong>Page metadata</strong><span>{pageNames.length} archive image(s)</span></div><small>Page types and double-page flags are written into ComicInfo.xml.</small></div>
          {pages.length ? (
            <details className="metadata-page-details">
              <summary>Show page-level fields</summary>
              <div className="metadata-page-list">
              {pages.map((page) => (
                <div className="metadata-page-row" key={page.image}>
                  <strong>Page {page.image + 1}</strong>
                  <select aria-label={"Type for page " + (page.image + 1)} value={page.type ?? ""} onChange={(event) => updatePage(page.image, { type: event.target.value })}><option value="">Not set</option>{pageTypes.map((type) => <option key={type}>{type}</option>)}</select>
                  <label className="metadata-page-double"><span>Double page</span><select aria-label={"Double page for page " + (page.image + 1)} value={page.double_page === true ? "true" : page.double_page === false ? "false" : ""} onChange={(event) => updatePage(page.image, { double_page: event.target.value === "" ? undefined : event.target.value === "true" })}><option value="">Not set</option><option value="false">No</option><option value="true">Yes</option></select></label>
                  <input aria-label={"Bookmark for page " + (page.image + 1)} placeholder="Bookmark (optional)" value={page.bookmark ?? ""} onChange={(event) => updatePage(page.image, { bookmark: event.target.value })} />
                </div>
              ))}
              </div>
            </details>
          ) : (
            <p className="muted">Page-level ComicInfo entries are not currently present. Page thumbnails and archive image ordering will be added in a later pass.</p>
          )}
        </div>
      )}
      <div className="metadata-editor-footer">
        <span>{hasChanges ? changedFields.length + (pagesTouched ? 1 : 0) + " unsaved change group(s)" : "No unsaved changes"}</span>
        <button className="primary-button" onClick={() => void saveMetadata()} disabled={!hasChanges || saving}>{saving ? "Saving..." : archiveType.toLowerCase() === "cbr" ? "Save metadata / convert to CBZ" : "Save metadata"}</button>
      </div>
    </section>
  );
}
