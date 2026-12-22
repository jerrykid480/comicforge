import { useRef, useState } from "react";
import { AlertCircle, CheckCircle2, Clock3, LoaderCircle, Sparkles, X } from "lucide-react";
import { runBatch, type BatchOutcome } from "./shared/batchProcessing";
import { filenamePublicationYear, selectIssueCandidate, selectSeriesCandidate, selectSeriesFromCrossVolumeIssues } from "./shared/identificationMatching";
import { buildProductNotes } from "./shared/productProvenance";
import type { ComicInspection } from "./shared/comicTypes";

type Inspection = Pick<ComicInspection, "archive_type" | "metadata">;
type BatchFile = { path: string; inspection: Inspection };
type BatchReviewProposal = { volume: any; issue: any; metadata: Record<string, string>; enrichmentError?: string };
type BatchItemResult = { status: "saved" | "review" | "skipped"; detail: string; proposal?: BatchReviewProposal };
type Props = {
  files: BatchFile[];
  productName: string;
  appVersion: string;
  schemaVersion: string;
  onClose: () => void;
  onSaved: (originalPath: string, inspection: any, savedPath?: string) => void;
  onReviewReady: (items: Array<{ path: string; proposal?: BatchReviewProposal }>) => void;
};

async function postJson(url: string, body: unknown): Promise<any> {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "The request failed.");
  return payload;
}

function filenameIssueNumber(path: string, metadata: Record<string, any>): { number: string; collectedRange: string | null } {
  const embedded = String(metadata.issue_number ?? "").trim();
  if (/^\d+(?:\.\d+)?\s*-\s*\d+(?:\.\d+)?$/.test(embedded)) {
    return { number: "", collectedRange: embedded };
  }
  if (embedded) return { number: embedded, collectedRange: null };
  const filename = path.split(/[\\/]/).pop() ?? "";
  const withoutExtension = filename.replace(/\.(?:cbz|cbr)$/i, "");
  const filenameCore = withoutExtension.replace(/(?:\s*[\[(][^)\]]*[)\]])+\s*$/, "").trim();
  const explicit = withoutExtension.match(/#\s*(\d+(?:\.\d+)?)/i);
  const trailing = filenameCore.match(/(?:^|[\s._-])#?(\d+(?:\.\d+)?)$/);
  return { number: explicit?.[1] ?? trailing?.[1] ?? "", collectedRange: null };
}

function provenanceFallback(volume: any, issue: any, metadata: Record<string, any>): Record<string, string> {
  const publisher = volume.publisher?.name ?? volume.publisher;
  const values: Record<string, unknown> = {
    ...(String(metadata.series ?? "").trim() ? {} : { series: volume.name }),
    issue_number: issue.issue_number,
    title: issue.name,
    publisher,
    count: volume.count_of_issues,
    year: issue.cover_date?.slice(0, 4),
    summary: issue.deck ?? issue.description,
    web: issue.site_detail_url,
  };
  return Object.fromEntries(Object.entries(values)
    .filter(([, value]) => value !== null && value !== undefined && String(value).trim())
    .map(([key, value]) => [key, String(value).trim()]));
}

function hasMetadataChanges(updates: Record<string, string>, existing: Record<string, any>): boolean {
  return Object.entries(updates).some(([field, value]) => {
    if (field === "notes" || !String(value ?? "").trim()) return false;
    return String(existing[field] ?? "").trim() !== String(value).trim();
  });
}

export default function BatchIdentification({ files, productName, appVersion, schemaVersion, onClose, onSaved, onReviewReady }: Props) {
  const [running, setRunning] = useState(false);
  const [finished, setFinished] = useState(false);
  const [cancelled, setCancelled] = useState(false);
  const cancelRequestedRef = useRef(false);
  const [autoSaveMatches, setAutoSaveMatches] = useState(false);
  const [progress, setProgress] = useState(0);
  const [current, setCurrent] = useState<{ path: string; stage: string } | null>(null);
  const [outcomes, setOutcomes] = useState<BatchOutcome<BatchFile, BatchItemResult>[]>([]);

  async function processFile(file: BatchFile): Promise<BatchItemResult> {
    const metadata = file.inspection.metadata ?? {};
    const filename = file.path.split(/[\\/]/).pop() ?? file.path;
    const baseName = filename.replace(/\.(?:cbz|cbr)$/i, "");
    const inferredSeries = String(metadata.series ?? "").trim() || baseName;
    const issueClue = filenameIssueNumber(file.path, metadata);
    const issueYear = filenamePublicationYear(file.path) ?? (String(metadata.year ?? "").trim() || null);
    const hasEmbeddedComicInfo = file.inspection.metadata_source === "ComicInfo.xml";

    setCurrent({
      path: file.path,
      stage: hasEmbeddedComicInfo
        ? "Checking saved IDs and searching ComicVine series."
        : "No ComicInfo.xml found. Running a full ComicVine search.",
    });
    const search = await postJson("/api/providers/comicvine/search", {
      query: inferredSeries,
      publisher: metadata.publisher ?? null,
      year: issueYear,
      series_year: metadata.series_year ?? null,
      title: metadata.title ?? null,
      format: metadata.format ?? null,
      notes: metadata.notes ?? null,
      comic_path: file.path,
      issue_number: issueClue.number || null,
      force_search: !hasEmbeddedComicInfo,
      use_filename_parser: !String(metadata.series ?? "").trim(),
      max_pages: 5,
    });
    const seriesCandidates: any[] = Array.isArray(search.candidates) ? search.candidates : [];
    const seriesSelection = selectSeriesCandidate(seriesCandidates, search, true);
    let volume = seriesSelection.candidate?.volume ?? null;
    let issueSelection: any = null;
    let selectionReason = seriesSelection.reason;

    if (!volume && issueClue.number && issueYear) {
      const possibleVolumes = seriesCandidates.filter((candidate: any) => {
        const title = candidate.evidence?.find((item: any) => item.code === "series_title");
        const publisherConflict = candidate.evidence?.some((item: any) =>
          item.code === "publisher" && item.status === "conflict"
        );
        return title && ["exact", "close", "composite"].includes(title.status) && !publisherConflict;
      }).slice(0, 20);
      if (possibleVolumes.length) {
        setCurrent({ path: file.path, stage: "Resolving ambiguous series using issue number, year, and cover evidence." });
        const crossSearch = await postJson("/api/providers/comicvine/issues", {
          volume_ids: possibleVolumes.map((candidate: any) => Number(candidate.volume.id)),
          issue_number: issueClue.number,
          year: issueYear,
          comic_path: file.path,
          limit: 100,
          max_pages: 5,
        });
            const crossCandidates = Array.isArray(crossSearch.candidates) ? crossSearch.candidates : [];
        const crossMatch = selectSeriesFromCrossVolumeIssues(possibleVolumes, crossCandidates, issueClue.number, issueYear);
        if (crossMatch) {
          volume = crossMatch.volume;
          issueSelection = { issue: crossMatch.issue };
          selectionReason = crossMatch.coverMatch ? "unique issue and exact cover across series runs" : "unique issue number and publication year across series runs";
        }
      }
    }
    if (!volume) {
      return {
        status: autoSaveMatches ? "skipped" : "review",
        detail: autoSaveMatches
          ? "No sufficiently confident series match. Left unchanged."
          : "Series match is ambiguous or lacks sufficient evidence. " + seriesCandidates.length + " candidate(s) found.",
      };
    }

    if (!issueSelection) {
      setCurrent({ path: file.path, stage: "Checking issue number, year, and cover against " + volume.name + "." });
      const issueSearch = await postJson("/api/providers/comicvine/issues", {
        volume_id: Number(volume.id),
        issue_number: issueClue.number || null,
        year: issueYear,
        collected_issue_range: issueClue.collectedRange,
        comic_path: file.path,
        limit: 100,
        max_pages: 5,
      });
        const preferredSavedIssueId = search.saved_id_verification?.verified
        && search.saved_issue_resolution?.issue?.id
        && Number(search.saved_issue_resolution?.volume?.id ?? search.saved_issue_resolution?.issue?.volume?.id) === Number(volume.id)
        ? Number(search.saved_issue_resolution.issue.id)
        : null;
      const issueCandidates = Array.isArray(issueSearch.candidates) ? issueSearch.candidates : [];
      issueSelection = selectIssueCandidate(
        issueCandidates, issueClue.number, preferredSavedIssueId, Boolean(issueClue.collectedRange),
      );
    }
    if (!issueSelection) {
      return {
        status: autoSaveMatches ? "skipped" : "review",
        detail: autoSaveMatches
          ? "No sufficiently confident issue match for " + volume.name + ". Left unchanged."
          : "Series " + volume.name + " was identified, but no single issue has sufficiently strong evidence.",
      };
    }
    const issue = issueSelection.issue;
    setCurrent({ path: file.path, stage: "Retrieving full issue metadata and creator credits." });
    const updates: Record<string, string> = provenanceFallback(volume, issue, metadata);
    let enrichmentError: string | undefined;
    try {
      const enriched = await postJson("/api/providers/comicvine/issue-metadata", {
        issue_id: Number(issue.id),
        existing_metadata: metadata,
      });
      Object.assign(updates, enriched.metadata ?? {});
    } catch (reason) {
      enrichmentError = reason instanceof Error ? reason.message : "Unknown error.";
    }
    if (!autoSaveMatches) {
      updates.notes = buildProductNotes(
        productName, Number(issue.id), Number(volume.id), appVersion, schemaVersion,
      );
      const proposal: BatchReviewProposal = {
        volume,
        issue,
        metadata: updates,
        ...(enrichmentError ? { enrichmentError } : {}),
      };
      const detail = enrichmentError
        ? "Strong match found: " + volume.name + " #" + String(issue.issue_number ?? "?") + ". Full metadata retrieval failed, but available fields are ready for review: " + enrichmentError
        : "Strong match found: " + volume.name + " #" + String(issue.issue_number ?? "?") + ". Full metadata is ready for review. Nothing has been saved.";
      return { status: "review", detail, proposal };
    }

    if (enrichmentError) {
      return {
        status: "skipped",
        detail: "Full metadata retrieval failed. Left unchanged instead of saving an incomplete result.",
      };
    }

    if (!hasMetadataChanges(updates, metadata)) {
      return {
        status: "skipped",
        detail: "ComicVine metadata already matches the embedded metadata. No changes saved.",
      };
    }

    updates.notes = buildProductNotes(
      productName, Number(issue.id), Number(volume.id), appVersion, schemaVersion,
    );
    setCurrent({ path: file.path, stage: "Saving changed ComicInfo metadata." });
    const saved = await postJson("/api/comics/save-metadata", {
      path: file.path,
      updates,
      series_year: volume.start_year == null ? null : String(volume.start_year),
    });
    if (!saved.inspection) throw new Error("Save completed without returning the updated inspection.");
    onSaved(file.path, saved.inspection, saved.path);
    return { status: "saved", detail: "Saved " + volume.name + " #" + String(issue.issue_number ?? "?") + " using " + selectionReason + "." };
  }

  async function startBatch() {
    if (running || finished) return;
    cancelRequestedRef.current = false;
    setCancelled(false);
    setRunning(true);
    setProgress(0);
    setOutcomes([]);
    const results = await runBatch(files, processFile, (completed, currentOutcomes) => {
      setProgress(completed);
      setOutcomes(currentOutcomes);
    }, () => !cancelRequestedRef.current);
    setOutcomes(results);
    setCurrent(null);
    setRunning(false);
    setCancelled(cancelRequestedRef.current);
    setFinished(true);
  }

  function stopAfterCurrentComic() {
    cancelRequestedRef.current = true;
  }

  const savedCount = outcomes.filter((outcome) => outcome.ok && outcome.value.status === "saved").length;
  const reviewCount = outcomes.filter((outcome) => outcome.ok && outcome.value.status === "review").length;
  const skippedCount = outcomes.filter((outcome) => outcome.ok && outcome.value.status === "skipped").length;
  const failureCount = outcomes.filter((outcome) => !outcome.ok).length;

  return (
    <div className="modal-backdrop bulk-edit-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget && !running) onClose(); }}>
      <section className="detail-modal bulk-edit-modal batch-identification-modal" role="dialog" aria-modal="true" aria-labelledby="batch-identification-title">
        <header className="modal-header">
          <div>
            <p className="eyebrow">COMICVINE BATCH IDENTIFICATION</p>
            <h2 id="batch-identification-title">Auto identify and save</h2>
            <p className="modal-subtitle">Search {files.length} comics independently. Matches are reviewed before saving unless automatic saving is enabled.</p>
          </div>
          <button className="icon-button" aria-label="Close batch identification" onClick={onClose} disabled={running}><X size={19} /></button>
        </header>
        <div className="batch-intro">
          <div className="batch-intro-icon"><Sparkles size={17} /></div>
          <p>Each comic is checked independently. Comics with embedded ComicInfo.xml can use verified saved ComicVine IDs. Comics without it always receive a full ComicVine search. Automatic saving only rewrites archives when a confident match adds or changes metadata. Uncertain or unchanged comics are left untouched.</p>
        </div>
        <label className="batch-review-option">
          <input type="checkbox" checked={autoSaveMatches} onChange={(event) => setAutoSaveMatches(event.target.checked)} disabled={running || finished} />
          <span><strong>Automatically save strong matches</strong><small>When enabled, save only confident matches that add or change metadata. Comics with no changes, uncertain matches, or incomplete metadata are left untouched. When disabled, prepare identified matches for manual review without saving.</small></span>
        </label>
        {(running || finished) && (
          <section className="batch-progress-panel" role="status" aria-live="polite">
            <div className="batch-progress-topline">
              <div>
                <strong>{running ? "Identifying comics" : cancelled ? "Batch stopped" : "Identification complete"}</strong>
                <small>{running ? "Working through the selected files" : "Here is the result for this batch"}</small>
              </div>
              <span className="batch-progress-count">{progress} <i>/</i> {files.length}</span>
            </div>
            <div className="batch-progress-track"><span style={{ width: (progress / files.length * 100) + "%" }} /></div>
            <div className="batch-result-summary">
              <div><strong className="batch-count-saved">{savedCount}</strong><span>Saved</span></div>
              <div><strong className="batch-count-review">{reviewCount}</strong><span>Needs review</span></div>
              <div><strong className="batch-count-skipped">{skippedCount}</strong><span>Skipped</span></div>
              <div><strong className="batch-count-failed">{failureCount}</strong><span>Failed</span></div>
            </div>
            {current && (
              <div className="batch-current-task">
                <LoaderCircle size={15} className="batch-current-spinner" />
                <div><strong>{current.path.split(/[\\/]/).pop()}</strong><span>{current.stage}</span></div>
              </div>
            )}
            {finished && <p className="batch-finished-note"><CheckCircle2 size={15} /> {cancelled ? "The batch was stopped safely after the current comic." : "All selected comics have been processed."}</p>}
          </section>
        )}
        <div className="batch-list-heading"><strong>Selected comics</strong><span>{files.length} total</span></div>
        <div className="batch-identification-list">
          {files.map((file) => {
            const outcome = outcomes.find((item) => item.item.path === file.path);
            const active = current?.path === file.path;
            const filename = file.path.split(/[\\/]/).pop() ?? file.path;
            const state = outcome?.ok
              ? outcome.value.status
              : outcome ? "failed" : active ? "active" : "waiting";
            return (
              <div className={"batch-identification-row batch-row-" + state} key={file.path}>
                <div className="batch-file-copy">
                  <strong title={filename}>{filename}</strong>
                  <small>{!outcome ? active ? current?.stage : "Ready to process" : !outcome.ok ? outcome.error : outcome.value.detail}</small>
                </div>
                <span className={"batch-state-pill batch-state-" + state}>
                  {state === "saved" ? <><CheckCircle2 size={13} /> Saved</>
                    : state === "review" ? <><AlertCircle size={13} /> Review</>
                    : state === "skipped" ? <><Clock3 size={13} /> Skipped</>
                    : state === "failed" ? <><AlertCircle size={13} /> Failed</>
                    : state === "active" ? <><LoaderCircle size={13} /> Working</>
                    : <><Clock3 size={13} /> Waiting</>}
                </span>
              </div>
            );
          })}
        </div>
        <footer className="modal-footer">
          <span>{files.length} comic(s) selected</span>
          {finished ? (
            reviewCount > 0 ? (
              <button
                className="primary-button"
                onClick={() => {
                  const reviewItems = outcomes.flatMap((outcome) => {
                    if (!outcome.ok || outcome.value.status !== "review") return [];
                    return [{ path: outcome.item.path, proposal: outcome.value.proposal }];
                  });
                  onReviewReady(reviewItems);
                }}
              >
                Review
              </button>
            ) : (
              <button className="primary-button" onClick={onClose}>Done</button>
            )
          ) : (
            <>
              <button className="secondary-button" onClick={running ? stopAfterCurrentComic : onClose}>{running ? "Stop after current comic" : "Cancel"}</button>
              <button className="primary-button" onClick={() => void startBatch()} disabled={running || !files.length}>
                <Sparkles size={15} /> {running ? "Identifying..." : "Start batch identification"}
              </button>
            </>
          )}
        </footer>
      </section>
    </div>
  );
}
