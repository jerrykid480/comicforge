import { useEffect, useMemo, useRef, useState } from "react";
import { BookOpen, CheckCircle2, ChevronLeft, Database, FileArchive, FilePlus2, Folder, FolderOpen, RefreshCw, Search, Sparkles, X } from "lucide-react";
import MetadataEditor from "./MetadataEditor";

type ApiStatus = { name: string; version: string; phase: string; comicinfo_schema_version: string };
type Entry = { name: string; path: string; kind: "directory" | "file"; size_bytes?: number };
type BrowseResult = { path: string; parent: string | null; entries: Entry[]; truncated: boolean };
type Inspection = {
  filename: string; archive_type: string; valid: boolean; entry_count: number;
  page_count: number; cover_entry: string | null; file_size_bytes: number;
  metadata_source: string | null; metadata_schema_valid?: boolean | null; metadata: Record<string, any> | null; pages: string[];
};
type InspectionResult = { path: string; ok: boolean; inspection?: Inspection; error?: string };
type CacheStats = { total_entries: number; total_bytes: number; max_bytes: number; database: string; last_cleanup_at?: string | null; categories: Record<string, { entries: number; bytes: number; retention_days: number; next_expiry?: string }> };
type PickerMode = "files" | "directory" | null;

type IdentifySessionState = {
  sessionId: number; comicPath: string | null; open: boolean; busy: boolean;
  error: string | null; log: string[]; stage: "series" | "issues" | "review";
  resultLayout: "grid" | "list"; activityOpen: boolean; seriesSearchQuery: string;
  seriesCandidates: any[]; issueCandidates: any[]; selectedVolume: any | null;
  selectedIssue: any | null; savedIssueId: number | null; issueSearchNumber: string;
  collectedRangeHint: boolean; searchProvider: "ComicVine" | "GCD"; gcdSearchQuery: string;
};

function createIdentifySession(sessionId = 0, comicPath: string | null = null): IdentifySessionState {
  return {
    sessionId, comicPath, open: false, busy: false, error: null, log: [],
    stage: "series", resultLayout: "grid", activityOpen: false, seriesSearchQuery: "",
    seriesCandidates: [], issueCandidates: [], selectedVolume: null, selectedIssue: null,
    savedIssueId: null, issueSearchNumber: "", collectedRangeHint: false,
    searchProvider: "ComicVine", gcdSearchQuery: "",
  };
}

function formatComicVineTimestamp(date = new Date()) {
  const pad = (value: number) => String(value).padStart(2, "0");
  return date.getFullYear() + "-" + pad(date.getMonth() + 1) + "-" + pad(date.getDate()) + " " + pad(date.getHours()) + ":" + pad(date.getMinutes()) + ":" + pad(date.getSeconds());
}

function buildComicSmithNotes(existingNotes: string, issueId: number, volumeId: number, appVersion: string, schemaVersion: string) {
  const retainedLines = existingNotes
    .split(/\r?\n/)
    .filter((line) => !/^\s*Tagged\s+with\s+(?:ComicTagger|InkTag|ComicSmith)\b/i.test(line));
  const provenance = "Tagged with ComicSmith " + appVersion + " using info from Comic Vine on " + formatComicVineTimestamp() + ". [Volume ID " + volumeId + "] [Issue ID " + issueId + "] [ComicInfo Schema v" + schemaVersion + "]";
  return [...retainedLines.filter((line) => line.trim()), provenance].join("\n");
}
function normalizeIssueNumber(value: unknown): string {
  const raw = String(value ?? "").trim().toLocaleLowerCase();
  const match = raw.match(/^0*(\d+)(?:\.(\d+))?([a-z]{0,3})$/i);
  if (!match) return raw;
  return String(Number(match[1])) + (match[2] !== undefined ? "." + match[2] : "") + match[3].toLocaleLowerCase();
}

function formatSize(bytes = 0) {
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + " KiB";
  return (bytes / (1024 * 1024)).toFixed(1) + " MiB";
}

export default function App() {
  const [apiStatus, setApiStatus] = useState<ApiStatus | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [pickerMode, setPickerMode] = useState<PickerMode>(null);
  const [pickerBrowse, setPickerBrowse] = useState<BrowseResult | null>(null);
  const [pickerPath, setPickerPath] = useState(".");
  const [pickerSelection, setPickerSelection] = useState<string[]>([]);
  const [pickerLoading, setPickerLoading] = useState(false);
  const [pickerError, setPickerError] = useState<string | null>(null);
  const [results, setResults] = useState<InspectionResult[]>([]);
  const [activeResultPath, setActiveResultPath] = useState<string | null>(null);
  const [inspecting, setInspecting] = useState(false);
  const [saveFlash, setSaveFlash] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cacheOpen, setCacheOpen] = useState(false);
  const [cacheStats, setCacheStats] = useState<CacheStats | null>(null);
  const [cacheBusy, setCacheBusy] = useState(false);
  const [cacheError, setCacheError] = useState<string | null>(null);
  const [gcdAvailable, setGcdAvailable] = useState(false);
  const [gcdStatusLoading, setGcdStatusLoading] = useState(false);
  const [gcdStatusMessage, setGcdStatusMessage] = useState("Checking GCD credentials...");
  const [identifySession, setIdentifySession] = useState<IdentifySessionState>(() => createIdentifySession());
  const identifyOpen = identifySession.open;
  const identifyBusy = identifySession.busy;
  const identifyError = identifySession.error;
  const identifyLog = identifySession.log;
  const identifyStage = identifySession.stage;
  const resultLayout = identifySession.resultLayout;
  const activityOpen = identifySession.activityOpen;
  const seriesSearchQuery = identifySession.seriesSearchQuery;
  const seriesCandidates = identifySession.seriesCandidates;
  const issueCandidates = identifySession.issueCandidates;
  const selectedVolume = identifySession.selectedVolume;
  const selectedIssue = identifySession.selectedIssue;
  const savedIssueId = identifySession.savedIssueId;
  const issueSearchNumber = identifySession.issueSearchNumber;
  const collectedRangeHint = identifySession.collectedRangeHint;
  const searchProvider = identifySession.searchProvider;
  const gcdSearchQuery = identifySession.gcdSearchQuery;
  function setIdentifyField<K extends keyof IdentifySessionState>(
    key: K, value: IdentifySessionState[K] | ((current: IdentifySessionState[K]) => IdentifySessionState[K]),
  ) {
    setIdentifySession((current) => ({
      ...current,
      [key]: typeof value === "function"
        ? (value as (current: IdentifySessionState[K]) => IdentifySessionState[K])(current[key])
        : value,
    }));
  }
  const setIdentifyBusy = (value: boolean) => setIdentifyField("busy", value);
  const setIdentifyError = (value: string | null) => setIdentifyField("error", value);
  const setIdentifyLog = (value: string[] | ((current: string[]) => string[])) => setIdentifyField("log", value);
  const setIdentifyStage = (value: IdentifySessionState["stage"]) => setIdentifyField("stage", value);
  const setResultLayout = (value: IdentifySessionState["resultLayout"]) => setIdentifyField("resultLayout", value);
  const setActivityOpen = (value: boolean | ((current: boolean) => boolean)) => setIdentifyField("activityOpen", value);
  const setSeriesSearchQuery = (value: string) => setIdentifyField("seriesSearchQuery", value);
  const setSeriesCandidates = (value: any[]) => setIdentifyField("seriesCandidates", value);
  const setIssueCandidates = (value: any[]) => setIdentifyField("issueCandidates", value);
  const setSelectedVolume = (value: any | null) => setIdentifyField("selectedVolume", value);
  const setSelectedIssue = (value: any | null) => setIdentifyField("selectedIssue", value);
  const setSavedIssueId = (value: number | null) => setIdentifyField("savedIssueId", value);
  const setIssueSearchNumber = (value: string) => setIdentifyField("issueSearchNumber", value);
  const setCollectedRangeHint = (value: boolean) => setIdentifyField("collectedRangeHint", value);
  const [identifiedMatch, setIdentifiedMatch] = useState<{ comicPath: string; volume: any; issue: any; metadata: Record<string, string>; enrichmentError?: string } | null>(null);
  const identifyAbortRef = useRef<AbortController | null>(null);
  const identifySessionIdRef = useRef(0);
  const activeResult = results.find((item) => item.path === activeResultPath) ?? results[0] ?? null;

  useEffect(() => {
    if (identifySession.open && identifySession.comicPath && activeResultPath !== identifySession.comicPath) resetIdentifySession();
  }, [activeResultPath, identifySession.open, identifySession.comicPath]);

  useEffect(() => {
    if (!identifySession.open || identifySession.stage !== "series") return;
    const controller = new AbortController();
    setGcdStatusLoading(true);
    setGcdAvailable(false);
    setGcdStatusMessage("Checking GCD credentials...");
    fetch("/api/providers/gcd/status", { signal: controller.signal })
      .then(async (response) => {
        const status = await response.json();
        if (!response.ok || !status.enabled) {
          setGcdAvailable(false);
          setGcdStatusMessage(status.message ?? "GCD credentials are missing or could not be authenticated.");
          return;
        }
        setGcdAvailable(true);
        setGcdStatusMessage("GCD credentials verified. GCD search is available.");
      })
      .catch((reason: Error) => {
        if (reason.name === "AbortError") return;
        setGcdAvailable(false);
        setGcdStatusMessage("Unable to verify GCD credentials: " + reason.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setGcdStatusLoading(false);
      });
    return () => controller.abort();
  }, [identifySession.open, identifySession.stage]);

  useEffect(() => {
    fetch("/api/status").then((response) => {
      if (!response.ok) throw new Error("API returned " + response.status);
      return response.json() as Promise<ApiStatus>;
    }).then(setApiStatus).catch((reason: Error) => setApiError(reason.message));
  }, []);

  useEffect(() => {
    if (!pickerMode && !cacheOpen) return;
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setPickerMode(null);
        setCacheOpen(false);
      }
    }
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [pickerMode, cacheOpen]);

  function addIdentifyLog(message: string) {
    setIdentifyLog((current) => [...current, new Date().toLocaleTimeString() + "  " + message]);
  }

  function isCurrentIdentifyRequest(sessionId: number, controller: AbortController) {
    return identifySessionIdRef.current === sessionId && !controller.signal.aborted;
  }

  function resetIdentifySession() {
    identifyAbortRef.current?.abort();
    identifySessionIdRef.current += 1;
    identifyAbortRef.current = null;
    setIdentifySession(createIdentifySession(identifySessionIdRef.current));
  }

  async function tryAutoSelectSeries(candidates: any[], payload: any, requestedIssueNumber = issueSearchNumber, sessionId = identifySessionIdRef.current, controller = identifyAbortRef.current) {
    if (!candidates.length) return false;
    const warnings: string[] = Array.isArray(payload.warnings) ? payload.warnings : [];
    const savedIssue = payload.saved_issue_resolution?.issue;
    const savedIssueVolumeId = Number(payload.saved_issue_resolution?.volume?.id ?? savedIssue?.volume?.id);
    const savedVolumeConflict = warnings.some((warning) => /saved volume id .* differs from the parent volume/i.test(warning));
    const savedCandidate = !savedVolumeConflict && candidates.find((candidate) =>
      candidate.evidence?.some((item: any) => item.code === "previous_volume_id" && item.status === "match")
      && (!savedIssue || !savedIssueVolumeId || Number(candidate.volume.id) === savedIssueVolumeId)
    );
    let chosen = savedCandidate;
    let reason = "verified saved ComicVine Volume ID";
    if (!chosen) {
      const eligible = candidates.filter((candidate) => candidate.provider !== "GCD").filter((candidate) => {
        const evidence = candidate.evidence ?? [];
        const title = evidence.find((item: any) => item.code === "series_title");
        const hasTitleSupport = title && ["exact", "close"].includes(title.status);
        const hasConflict = evidence.some((item: any) =>
          (item.code === "publisher" && item.status === "conflict")
          || (item.code === "start_year" && item.status === "conflict")
        );
        return hasTitleSupport && !hasConflict && Number(candidate.score) >= 50;
      });
      const first = eligible[0];
      const second = eligible[1];
      if (first && (!second || Number(first.score) - Number(second.score) >= 15)) {
        chosen = first;
        reason = "clear title, publisher, and year evidence";
      }
    }
    if (!chosen) {
      addIdentifyLog("Series candidates need manual selection because the best match is ambiguous or lacks enough evidence.");
      return false;
    }
    addIdentifyLog("Auto-selected series " + chosen.volume.name + " using " + reason + ".");
    const preferredSavedIssueId = payload.saved_issue_resolution?.issue?.id
      ? Number(payload.saved_issue_resolution.issue.id)
      : null;
    if (!controller || !isCurrentIdentifyRequest(sessionId, controller)) return false;
    await loadIssuesForVolume(chosen.volume, requestedIssueNumber, preferredSavedIssueId, sessionId, controller);
    return isCurrentIdentifyRequest(sessionId, controller);
  }

  async function searchGcdCandidates(query: string, metadata: Record<string, any>, number: string, year: string, sessionId: number, controller: AbortController) {
    try {
      const statusResponse = await fetch("/api/providers/gcd/status", { signal: controller.signal });
      const status = await statusResponse.json();
      if (!isCurrentIdentifyRequest(sessionId, controller)) return;
      if (!statusResponse.ok || !status.enabled) {
        const message = status.message ?? "GCD credentials are missing or could not be authenticated.";
        setGcdAvailable(false);
        setGcdStatusMessage(message);
        setIdentifyError(message);
        addIdentifyLog("GCD search skipped: " + message);
        return;
      }
      setGcdAvailable(true);
      setGcdStatusMessage("GCD credentials verified. GCD search is available.");
      addIdentifyLog("GCD credentials verified. Searching GCD.");
      const response = await fetch("/api/providers/gcd/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          query, series: metadata.series ?? "", title: metadata.title ?? "",
          number, year, publisher: metadata.publisher ?? "", limit: 20,
        }),
      });
      const payload = await response.json();
      if (!isCurrentIdentifyRequest(sessionId, controller)) return;
      if (!response.ok) throw new Error(payload.detail ?? "GCD search failed.");
      const candidates = (Array.isArray(payload.candidates) ? payload.candidates : []).map((candidate: any) => ({
        provider: "GCD",
        volume: {
          id: "gcd-" + candidate.issue_id,
          name: candidate.series?.name ?? candidate.issue?.series_name ?? "GCD series",
          start_year: candidate.series?.year_began ?? "",
          publisher: candidate.issue?.indicia_publisher ?? "",
          provider: "GCD",
          gcdCandidate: candidate,
        },
        score: candidate.score,
        evidence: candidate.evidence ?? [],
      }));
      setIdentifyField("seriesCandidates", candidates);
      addIdentifyLog("GCD returned " + candidates.length + " candidate(s).");
    } catch (reason) {
      if (!isCurrentIdentifyRequest(sessionId, controller)) return;
      if (reason instanceof DOMException && reason.name === "AbortError") return;
      const message = reason instanceof Error ? reason.message : "Unknown provider error";
      if (/authentication|credential|unauthorized|forbidden/i.test(message)) {
        setGcdAvailable(false);
        setGcdStatusMessage(message);
      }
      setIdentifyError("GCD search failed: " + message);
      addIdentifyLog("GCD search unavailable: " + message);
    }
  }

  function enterGcdSearch() {
    const metadata = activeResult?.inspection?.metadata ?? {};
    const query = [String(metadata.series ?? "").trim(), String(metadata.title ?? "").trim()].filter(Boolean).join(" ") || seriesSearchQuery;
    identifyAbortRef.current?.abort();
    setIdentifyField("searchProvider", "GCD");
    setIdentifyField("gcdSearchQuery", query);
    setSeriesCandidates([]);
    setIdentifyError(null);
    setIdentifyStage("series");
    setSelectedVolume(null);
    setSelectedIssue(null);
    setIssueCandidates([]);
    addIdentifyLog("Switched to GCD search. Enter a phrase and search GCD independently.");
  }

  async function submitGcdSearch() {
    const query = gcdSearchQuery.trim();
    if (!query || !activeResult?.inspection) return;
    identifyAbortRef.current?.abort();
    const sessionId = identifySessionIdRef.current;
    const controller = new AbortController();
    identifyAbortRef.current = controller;
    setIdentifyBusy(true);
    setIdentifyError(null);
    setSeriesCandidates([]);
    setSelectedVolume(null);
    setSelectedIssue(null);
    setIssueCandidates([]);
    addIdentifyLog("Searching GCD Everything for: " + query);
    try {
      const metadata = activeResult.inspection.metadata ?? {};
      await searchGcdCandidates(query, metadata, String(metadata.issue_number ?? issueSearchNumber), String(metadata.year ?? ""), sessionId, controller);
    } finally {
      if (isCurrentIdentifyRequest(sessionId, controller)) setIdentifyBusy(false);
    }
  }

  function selectGcdCandidate(candidate: any) {
    setSelectedVolume(candidate.volume);
    setSelectedIssue(candidate.volume.gcdCandidate.issue);
    setIdentifyStage("review");
    addIdentifyLog("Selected GCD record " + candidate.volume.gcdCandidate.source_url + ". Review before accepting it.");
  }

  async function startAutoIdentify() {
    setIdentifiedMatch(null);
    const inspection = activeResult?.inspection;
    if (!inspection || !activeResult?.ok) return;
    const metadata = inspection.metadata ?? {};
    const filename = activeResult.path.split("/").pop() ?? "";
    const baseName = filename.replace(/\.(cbz|cbr)$/i, "");
    const filenameCore = baseName.replace(/(?:\s*[\[(][^)\]]*[)\]])+\s*$/, "").trim();
    const explicitIssueMatch = baseName.match(/#\s*(\d+(?:\.\d+)?)/i);
    const trailingIssueMatch = filenameCore.match(/(?:^|[\s._-])#?(\d+(?:\.\d+)?)$/);
    const issueMatch = explicitIssueMatch ?? trailingIssueMatch;
    const yearMatch = baseName.match(/\b((?:19|20)\d{2})\b/);
    const filenameSeries = filenameCore.replace(/(?:^|[\s._-])#?\d+(?:\.\d+)?$/, "").replace(/[\s._-]+$/, "").trim();
    const inferredSeries = String(metadata.series ?? "").trim() || filenameSeries || baseName;
    const rawIssueNumber = String(metadata.issue_number ?? issueMatch?.[1] ?? "");
    const collectedRange = /^\d+(?:\.\d+)?\s*-\s*\d+(?:\.\d+)?$/.test(rawIssueNumber);
    const issueNumber = collectedRange ? "" : rawIssueNumber;
    // A title without a publication issue number is often the distinguishing
    // title of a collected edition (for example, Batman - Daylight).
    // Include it in the volume search instead of searching only the parent series.
    const editionTitle = !issueNumber ? String(metadata.title ?? "").trim() : "";
    const query = [inferredSeries, editionTitle].filter(Boolean).join(" ");
    identifyAbortRef.current?.abort();
    const sessionId = ++identifySessionIdRef.current;
    const controller = new AbortController();
    identifyAbortRef.current = controller;
    setIdentifySession({
      ...createIdentifySession(sessionId, activeResult.path), open: true, busy: true,
      seriesSearchQuery: query, gcdSearchQuery: query, searchProvider: "ComicVine",
      issueSearchNumber: issueNumber, collectedRangeHint: collectedRange,
    });
    addIdentifyLog("Reading embedded ComicInfo.xml and filename clues.");
    addIdentifyLog("Checking saved ComicVine identifiers in Notes.");
    if (collectedRange) addIdentifyLog("ComicInfo Number is a contained-issue range. It will not be compared with ComicVine publication issue numbers.");
    addIdentifyLog("Checking saved ComicVine IDs before searching ComicVine volumes: " + query);
    try {
      const response = await fetch("/api/providers/comicvine/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          query,
          publisher: metadata.publisher ?? null,
          year: metadata.year ?? yearMatch?.[1] ?? null,
          notes: metadata.notes ?? null,
          force_search: false,
          max_pages: 5,
        }),
      });
      const payload = await response.json();
      if (!isCurrentIdentifyRequest(sessionId, controller)) return;
      if (!response.ok) throw new Error(payload.detail ?? "ComicVine series search failed.");
      const candidates = Array.isArray(payload.candidates) ? payload.candidates : [];
      setSavedIssueId(payload.saved_issue_resolution?.issue?.id ? Number(payload.saved_issue_resolution.issue.id) : null);
      setIdentifyField("seriesCandidates", candidates.map((item: any) => ({ ...item, provider: "ComicVine" })));
      addIdentifyLog(payload.search_skipped_for_verified_saved_id
        ? "Verified saved ComicVine Volume ID, skipped broad series search."
        : "ComicVine returned " + candidates.length + " ranked series candidate(s).");
      if (payload.search_skipped_for_verified_saved_id) addIdentifyLog("A saved ComicVine volume ID was verified and included.");
      if (payload.warnings?.length) payload.warnings.forEach((warning: string) => addIdentifyLog("Warning: " + warning));
      if (!candidates.length) addIdentifyLog("No series candidates were found. Try correcting the series name in ComicInfo.xml.");
      else if (!(await tryAutoSelectSeries(candidates, payload, issueNumber, sessionId, controller)) && isCurrentIdentifyRequest(sessionId, controller)) addIdentifyLog("Select the correct series to search its issue records.");
    } catch (reason) {
      if (!isCurrentIdentifyRequest(sessionId, controller)) return;
      if (reason instanceof DOMException && reason.name === "AbortError") return;
      else {
        const message = reason instanceof Error ? reason.message : "Unable to identify this comic.";
        setIdentifyError("ComicVine search failed: " + message);
        addIdentifyLog("ComicVine search failed: " + message);
      }
    } finally {
      if (isCurrentIdentifyRequest(sessionId, controller)) setIdentifyBusy(false);
    }
  }

  async function rerunSeriesSearch() {
    const query = seriesSearchQuery.trim();
    if (!query || !activeResult?.inspection) return;
    identifyAbortRef.current?.abort();
    const sessionId = identifySessionIdRef.current;
    const controller = new AbortController();
    identifyAbortRef.current = controller;
    setIdentifyBusy(true);
    setIdentifyError(null);
    setSeriesCandidates([]);
    setIdentifyStage("series");
    setSelectedVolume(null);
    setIssueCandidates([]);
    setSelectedIssue(null);
    setIdentifyField("searchProvider", "ComicVine");
    addIdentifyLog("Searching ComicVine again using: " + query);
    try {
      const metadata = activeResult.inspection.metadata ?? {};
      const response = await fetch("/api/providers/comicvine/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          query,
          publisher: metadata.publisher ?? null,
          year: metadata.year ?? null,
          notes: metadata.notes ?? null,
          force_search: true,
          max_pages: 5,
        }),
      });
      const payload = await response.json();
      if (!isCurrentIdentifyRequest(sessionId, controller)) return;
      if (!response.ok) throw new Error(payload.detail ?? "ComicVine series search failed.");
      const candidates = Array.isArray(payload.candidates) ? payload.candidates : [];
      setSavedIssueId(payload.saved_issue_resolution?.issue?.id ? Number(payload.saved_issue_resolution.issue.id) : null);
      setIdentifyField("seriesCandidates", (current) => [
        ...current.filter((item: any) => item.provider === "GCD"),
        ...candidates.map((item: any) => ({ ...item, provider: "ComicVine" })),
      ]);
      addIdentifyLog("ComicVine re-search returned " + candidates.length + " ranked series candidate(s).");
      if (payload.warnings?.length) payload.warnings.forEach((warning: string) => addIdentifyLog("Warning: " + warning));
      if (candidates.length) await tryAutoSelectSeries(candidates, payload, issueSearchNumber, sessionId, controller);
    } catch (reason) {
      if (!isCurrentIdentifyRequest(sessionId, controller)) return;
      if (reason instanceof DOMException && reason.name === "AbortError") return;
      const message = reason instanceof Error ? reason.message : "Unable to search this series.";
      setIdentifyError("ComicVine re-search failed: " + message);
      addIdentifyLog("Re-search failed: " + message);
    } finally {
      if (isCurrentIdentifyRequest(sessionId, controller)) setIdentifyBusy(false);
    }
  }

  async function loadIssuesForVolume(
    volume: any,
    requestedNumber = issueSearchNumber,
    preferredSavedIssueId: number | null = savedIssueId,
    sessionId = identifySessionIdRef.current,
    requestController?: AbortController | null,
  ) {
    setSelectedVolume(volume);
    setIdentifyStage("issues");
    setSelectedIssue(null);
    setIssueCandidates([]);
    setIdentifyError(null);
    setIdentifyBusy(true);
    const controller = requestController ?? new AbortController();
    if (!requestController) {
      identifyAbortRef.current?.abort();
      identifyAbortRef.current = controller;
    }
    addIdentifyLog("Loading issue records for " + (volume.name ?? "selected series") + ".");
    try {
      const response = await fetch("/api/providers/comicvine/issues", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          volume_id: Number(volume.id),
          issue_number: requestedNumber.trim() || null,
          year: activeResult?.inspection?.metadata?.year ?? null,
          limit: 100,
          max_pages: 5,
        }),
      });
      const payload = await response.json();
      if (!isCurrentIdentifyRequest(sessionId, controller)) return;
      if (!response.ok) throw new Error(payload.detail ?? "ComicVine issue lookup failed.");
      const candidates = Array.isArray(payload.candidates) ? payload.candidates : [];
      setIssueCandidates(candidates);
      addIdentifyLog("Loaded " + candidates.length + " verified issue(s) from the selected series across " + payload.pages_fetched + " page(s).");
      addIdentifyLog(payload.exact_match_count
        ? "Found " + payload.exact_match_count + " exact issue-number match(es) within this series."
        : requestedNumber.trim()
          ? "No exact issue-number match exists in the loaded pages of this series. Other series will not be substituted."
          : "Showing the selected series' issue list.");
      if (payload.excluded_wrong_volume) addIdentifyLog("Excluded " + payload.excluded_wrong_volume + " issue record(s) belonging to a different ComicVine volume.");
      if (payload.excluded_missing_volume) addIdentifyLog("Excluded " + payload.excluded_missing_volume + " issue record(s) with no verifiable parent volume.");
      if (!candidates.length) addIdentifyLog("No verified issue records were returned for this series and issue number.");
      else if (requestedNumber.trim() || preferredSavedIssueId) {
        const wantedYear = String(activeResult?.inspection?.metadata?.year ?? "").trim();
        const savedIssueCandidate = preferredSavedIssueId
          ? candidates.find((candidate: any) => Number(candidate.issue?.id) === preferredSavedIssueId)
          : null;
        const exactCandidates = candidates.filter((candidate: any) =>
          normalizeIssueNumber(candidate.issue?.issue_number) === normalizeIssueNumber(requestedNumber)
        );
        const yearMatches = wantedYear ? exactCandidates.filter((candidate: any) =>
          String(candidate.issue?.cover_date ?? "").slice(0, 4) === wantedYear
        ) : [];
        const autoCandidate = savedIssueCandidate
          ?? (requestedNumber.trim() && yearMatches.length === 1
            ? yearMatches[0]
            : requestedNumber.trim() && !wantedYear && exactCandidates.length === 1
              ? exactCandidates[0]
              : null);
        if (autoCandidate) {
          setSelectedIssue(autoCandidate.issue);
          setIdentifyStage("review");
          addIdentifyLog(savedIssueCandidate ? "Auto-selected the verified saved ComicVine Issue ID. Review the covers before accepting it." : "Auto-selected the unique exact issue-number match" + (wantedYear ? " for cover year " + wantedYear : "") + ". Review the covers before accepting it.");
        } else {
          addIdentifyLog("Issue candidates need manual selection because there is no unique exact match supported by the available year information.");
        }
      } else addIdentifyLog("No issue number was supplied. Choose a publication manually, especially for collected editions.");
    } catch (reason) {
      if (!isCurrentIdentifyRequest(sessionId, controller)) return;
      if (reason instanceof DOMException && reason.name === "AbortError") return;
      const message = reason instanceof Error ? reason.message : "Unable to load issue records.";
      setIdentifyError(message);
      addIdentifyLog("Issue lookup failed: " + message);
    } finally {
      if (isCurrentIdentifyRequest(sessionId, controller)) setIdentifyBusy(false);
    }
  }

  function cancelIdentification() {
    setIdentifiedMatch(null);
    resetIdentifySession();
  }

  async function applyIdentifiedMatch() {
    if (!selectedVolume || !selectedIssue) return;
    const targetComicPath = activeResult?.path;
    if (!targetComicPath) return;
    const originalNotes = String(activeResult?.inspection?.metadata?.notes ?? "");
    const fallback: Record<string, string> = {};
    const volume = selectedVolume;
    const issue = selectedIssue;
    if (volume.provider === "GCD") {
      const gcd = volume.gcdCandidate;
      const publisher = issue.indicia_publisher || "";
      const values: Record<string, any> = {
        series: gcd?.series?.name ?? issue.series_name ?? volume.name,
        issue_number: issue.number,
        title: issue.title || issue.variant_name,
        publisher,
        year: String(issue.publication_date ?? issue.key_date ?? "").slice(0, 4),
        summary: (Array.isArray(issue.story_set) ? issue.story_set : []).map((story: any) => story.synopsis).filter(Boolean).join("\n\n"),
        web: gcd?.source_url,
      };
      for (const [key, value] of Object.entries(values)) {
        if (value !== null && value !== undefined && String(value).trim()) fallback[key] = String(value).trim();
      }
      const credits: Record<string, string[]> = { writer: [], penciller: [], inker: [], colorist: [], letterer: [], editor: [] };
      for (const story of Array.isArray(issue.story_set) ? issue.story_set : []) {
        for (const [source, target] of [["script", "writer"], ["pencils", "penciller"], ["inks", "inker"], ["colors", "colorist"], ["letters", "letterer"], ["editing", "editor"]]) {
          const names = String(story?.[source] ?? "").split(/[,;]/).map((name) => name.trim()).filter(Boolean);
          for (const name of names) if (!credits[target].includes(name)) credits[target].push(name);
        }
      }
      for (const [field, names] of Object.entries(credits)) if (names.length) fallback[field] = names.join(", ");
      const retainedLines = originalNotes.split(/\r?\n/).filter((line) => !/^\s*Tagged\s+with\s+(?:ComicTagger|InkTag|ComicSmith)\b/i.test(line));
      const gcdIssueId = String(gcd?.issue_id ?? issue?.id ?? "").trim();
      const gcdSeriesId = String(gcd?.series?.id ?? "").trim();
      const provenance = "Tagged with ComicSmith " + (apiStatus?.version ?? "0.1.0") + " using metadata from Grand Comics Database (GCD) on " + formatComicVineTimestamp() + ". [GCD Issue ID " + (gcdIssueId || "unknown") + "]" + (gcdSeriesId ? " [GCD Series ID " + gcdSeriesId + "]" : "") + ". Source: " + gcd.source_url + ". GCD data licensed CC BY-SA 4.0: https://creativecommons.org/licenses/by-sa/4.0/.";
      fallback.notes = [...retainedLines.filter((line) => line.trim()), provenance].join("\n");
      setIdentifiedMatch({ comicPath: targetComicPath, volume, issue, metadata: fallback });
      resetIdentifySession();
      return;
    }
    const publisher = volume.publisher?.name ?? volume.publisher;
    for (const [key, value] of Object.entries({
      series: volume.name,
      issue_number: issue.issue_number,
      title: issue.name,
      publisher,
      count: volume.count_of_issues,
      year: issue.cover_date?.slice(0, 4),
      summary: issue.deck ?? issue.description,
      web: issue.site_detail_url,
    })) {
      if (value !== null && value !== undefined && String(value).trim()) fallback[key] = String(value).trim();
    }
    setIdentifyBusy(true);
    addIdentifyLog("Fetching the selected ComicVine issue's full metadata and creator credits.");
    try {
      const response = await fetch("/api/providers/comicvine/issue-metadata", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ issue_id: Number(issue.id) }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Unable to retrieve issue credits.");
      const metadata = { ...fallback, ...(payload.metadata ?? {}) };
      metadata.notes = buildComicSmithNotes(
        originalNotes,
        Number(issue.id),
        Number(volume.id),
        apiStatus?.version ?? "0.1.0",
        apiStatus?.comicinfo_schema_version ?? "2.0",
      );
      setIdentifiedMatch({ comicPath: targetComicPath, volume, issue, metadata });
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : "Creator credits could not be retrieved.";
      fallback.notes = buildComicSmithNotes(
        originalNotes,
        Number(issue.id),
        Number(volume.id),
        apiStatus?.version ?? "0.1.0",
        apiStatus?.comicinfo_schema_version ?? "2.0",
      );
      setIdentifiedMatch({ comicPath: targetComicPath, volume, issue, metadata: fallback, enrichmentError: message });
    } finally {
      resetIdentifySession();
    }
  }

  async function browseTo(nextPath: string) {
    setPickerLoading(true);
    setPickerError(null);
    try {
      const response = await fetch("/api/files?path=" + encodeURIComponent(nextPath));
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Unable to browse mapped comics.");
      setPickerBrowse(payload as BrowseResult);
      setPickerPath(nextPath);
    } catch (reason) {
      setPickerError(reason instanceof Error ? reason.message : "Unable to browse mapped comics.");
    } finally {
      setPickerLoading(false);
    }
  }

  function openPicker(mode: Exclude<PickerMode, null>) {
    setPickerMode(mode);
    setPickerSelection([]);
    setPickerError(null);
    void browseTo(".");
  }

  const pickerFiles = useMemo(() => pickerBrowse?.entries.filter((entry) => entry.kind === "file") ?? [], [pickerBrowse]);

  function togglePickerFile(filePath: string) {
    setPickerSelection((current) => {
      if (current.includes(filePath)) return current.filter((item) => item !== filePath);
      if (current.length >= 100) {
        setPickerError("Select up to 100 comics at a time. Use Open dir for larger folders.");
        return current;
      }
      return [...current, filePath];
    });
  }

  async function inspectPaths(paths: string[]) {
    if (!paths.length) return;
    setInspecting(true);
    setError(null);
    setResults([]);
    setActiveResultPath(null);
    setIdentifiedMatch(null);
    resetIdentifySession();
    try {
      const response = await fetch("/api/comics/inspect-mapped", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ paths }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Inspection request failed.");
      const inspected = payload.results as InspectionResult[];
      setResults(inspected);
      setActiveResultPath(inspected.find((item) => item.ok)?.path ?? inspected[0]?.path ?? null);
      setPickerMode(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to inspect selected comics.");
    } finally {
      setInspecting(false);
    }
  }

  async function inspectDirectory() {
    setInspecting(true);
    setError(null);
    setResults([]);
    setActiveResultPath(null);
    setIdentifiedMatch(null);
    resetIdentifySession();
    try {
      const response = await fetch("/api/comics/inspect-folder", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path: pickerPath }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Folder inspection failed.");
      const inspected = payload.results as InspectionResult[];
      setResults(inspected);
      setActiveResultPath(inspected.find((item) => item.ok)?.path ?? inspected[0]?.path ?? null);
      setPickerMode(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to inspect this folder.");
    } finally {
      setInspecting(false);
    }
  }

  async function loadCacheStats() {
    setCacheBusy(true);
    setCacheError(null);
    try {
      const response = await fetch("/api/cache");
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Unable to load cache information.");
      setCacheStats(payload as CacheStats);
    } catch (reason) {
      setCacheError(reason instanceof Error ? reason.message : "Unable to load cache information.");
    } finally {
      setCacheBusy(false);
    }
  }

  async function runCacheAction(url: string, method: "POST" | "DELETE") {
    setCacheBusy(true);
    setCacheError(null);
    try {
      const response = await fetch(url, { method });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Cache operation failed.");
      setCacheStats(payload.stats as CacheStats);
    } catch (reason) {
      setCacheError(reason instanceof Error ? reason.message : "Cache operation failed.");
    } finally {
      setCacheBusy(false);
    }
  }

  return (
    <main className="app-shell">
      <section className="content workspace-content">
        <header className="topbar workspace-topbar">
          <div className="brand"><div className="brand-mark"><BookOpen size={21} /></div><span>ComicSmith</span></div>
          <nav className="menu-actions" aria-label="Main menu">
            <button className="primary-button" onClick={() => openPicker("files")}><FilePlus2 size={16} /> Open files</button>
            <button className="secondary-button" onClick={() => openPicker("directory")}><FolderOpen size={16} /> Open dir</button>
            <button className="secondary-button" onClick={() => { setCacheOpen(true); void loadCacheStats(); }}><Database size={15} /> Cache settings</button>
            <div className="connection"><span className={apiStatus ? "status-dot online" : "status-dot"} />{apiStatus ? "API connected" : apiError ? "API unavailable" : "Connecting"}</div>
          </nav>
        </header>


        {error && <p className="error-message" role="alert">{error}</p>}
        <section className="workspace-columns">
          <aside className="selected-files-panel">
            <div className="column-heading"><div><p className="eyebrow">SELECTION</p><h2>Selected files</h2></div><span className="count-pill">{results.length}</span></div>
            {results.length ? (
              <div className="selected-file-list">
                {results.map((item) => (
                  <button className={"selected-file" + (activeResult?.path === item.path ? " active" : "")} key={item.path} onClick={() => {
                    if (activeResult?.path !== item.path) {
                      setIdentifiedMatch(null);
                      resetIdentifySession();
                    }
                    setActiveResultPath(item.path);
                  }}>
                    <FileArchive size={18} />
                    <span><strong>{item.path.split("/").pop()}</strong><small>{item.ok && item.inspection ? item.inspection.archive_type.toUpperCase() + " · " + item.inspection.page_count + " pages" : item.error ?? "Inspection failed"}</small></span>
                    {item.ok ? <CheckCircle2 size={15} className="file-valid" /> : <X size={15} className="file-invalid" />}
                  </button>
                ))}
              </div>
            ) : (
              <div className="empty-selection"><Folder size={30} /><strong>No comics selected</strong><span>Use Open files to choose individual issues, or Open dir to inspect a folder recursively.</span></div>
            )}
          </aside>

          <section className={"metadata-panel" + (saveFlash ? " save-flash" : "")}>
            {activeResult ? (
              !activeResult.ok || !activeResult.inspection ? (
                <div className="metadata-empty-state"><p className="error-message">{activeResult.error ?? "Inspection failed."}</p></div>
              ) : (
                <>
                  <div className="column-heading detail-heading">
                    <div><p className="eyebrow">COMIC DETAILS</p><h2>{activeResult.path.split("/").pop()}</h2><p className="modal-subtitle">{activeResult.path}</p></div>
                    <div className="detail-actions"><button className="primary-button" onClick={() => void startAutoIdentify()}><Sparkles size={15} /> Auto Identify</button><span className="valid-pill"><CheckCircle2 size={15} /> Read-only</span></div>
                  </div>
                  <div className="comic-detail-layout">
                    <div className="cover-column">
                      <img className="cover-preview large-cover" src={"/api/comics/cover-preview?path=" + encodeURIComponent(activeResult.path)} alt={"Cover preview for " + activeResult.path.split("/").pop()} />
                      <span>Embedded cover</span>
                      <div className="cover-inspection-details" aria-label="Archive details">
                        <div><span>Format</span><strong>{activeResult.inspection.archive_type.toUpperCase()}</strong></div>
                        <div><span>Pages</span><strong>{activeResult.inspection.page_count}</strong></div>
                        <div><span>File size</span><strong>{formatSize(activeResult.inspection.file_size_bytes)}</strong></div>
                        <div><span>Metadata source</span><strong
                          className={activeResult.inspection.metadata_schema_valid === true ? "schema-status-valid" : activeResult.inspection.metadata_schema_valid === false ? "schema-status-invalid" : "schema-status-unknown"}
                          title={activeResult.inspection.metadata_schema_valid === true
                            ? "Green: ComicInfo.xml validates against Comicsmith's current ComicInfo v2.0 schema."
                            : activeResult.inspection.metadata_schema_valid === false
                              ? "Red: ComicInfo.xml does not validate against Comicsmith's current ComicInfo v2.0 schema."
                              : "No ComicInfo.xml is available to validate."}
                        >{activeResult.inspection.metadata_source ?? "No ComicInfo.xml found"}</strong></div>
                        <div className="cover-entry-fact"><span>Cover entry</span><strong>{activeResult.inspection.cover_entry ?? "Not identified"}</strong></div>
                      </div>
                    </div>
                    <div className="comic-metadata">
                      <div className="metadata-heading"><h3>Embedded ComicInfo.xml</h3><span>{activeResult.inspection.metadata_source ?? "Not present"}</span></div>
                      <MetadataEditor
                        key={activeResult.path}
                        path={activeResult.path}
                        archiveType={activeResult.inspection.archive_type}
                        metadata={activeResult.inspection.metadata}
                        metadataSource={activeResult.inspection.metadata_source}
                        pageNames={activeResult.inspection.pages ?? []}
                        proposedMetadata={identifiedMatch?.comicPath === activeResult.path ? identifiedMatch.metadata : null}
                        onSaved={(inspection, savedPath) => {
                          const nextPath = savedPath ?? activeResult.path;
                          setResults((current) => current.map((item) => item.path === activeResult.path
                            ? { ...item, path: nextPath, inspection }
                            : item));
                          setSaveFlash(true);
                          window.setTimeout(() => setSaveFlash(false), 1100);
                          if (savedPath && savedPath !== activeResult.path) {
                            setActiveResultPath(savedPath);

                          } else {

                          }
                        }}
                      />
                    </div>
                  </div>
                </>
              )
            ) : (
              <div className="metadata-empty-state"><Search size={30} /><strong>Metadata and cover preview</strong><span>After you open files or a directory, select an issue here to view its cover and embedded metadata.</span></div>
            )}
          </section>
        </section>

        <p className="footer-note">Automatic candidate preselection with manual review. ComicSmith does not automatically or periodically scan your folders.</p>
      </section>

      {identifyOpen && (
        <div className="modal-backdrop identify-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) cancelIdentification(); }}>
          <section className="detail-modal identify-modal" role="dialog" aria-modal="true" aria-labelledby="identify-title">
            <header className="modal-header">
              <div><p className="eyebrow">COMIC IDENTIFICATION</p><h2 id="identify-title">Identify comic</h2><p className="modal-subtitle">{activeResult?.path}</p></div>
              <button className="icon-button" aria-label="Close identification" onClick={cancelIdentification}><X size={19} /></button>
            </header>

            <div className="identify-workflow-steps" aria-label="Identification steps">
              <button className={identifyStage === "series" ? "active" : selectedVolume ? "complete" : ""} onClick={() => setIdentifyStage("series")}>1 <span>Series</span></button>
              <button className={identifyStage === "issues" ? "active" : selectedIssue ? "complete" : ""} disabled={!selectedVolume} onClick={() => setIdentifyStage("issues")}>2 <span>Issues</span></button>
              <button className={identifyStage === "review" ? "active" : ""} disabled={!selectedIssue} onClick={() => setIdentifyStage("review")}>3 <span>Review</span></button>
            </div>
            <div className="identify-context-strip">
              <img src={activeResult ? "/api/comics/cover-preview?path=" + encodeURIComponent(activeResult.path) : ""} alt="Local comic cover" />
              <div><span>IDENTIFYING LOCAL COMIC</span><strong>{activeResult?.path.split("/").pop()}</strong><small>{String(activeResult?.inspection?.metadata?.series ?? "Series not tagged")} · #{String(activeResult?.inspection?.metadata?.issue_number ?? issueSearchNumber ?? "?")}</small></div>
              <button className="activity-toggle" onClick={() => setActivityOpen((open) => !open)} aria-expanded={activityOpen}><span className={identifyBusy ? "working-pulse" : "status-dot online"} />{identifyBusy ? "Working" : "Activity"} <small>{identifyLog.length}</small></button>
            </div>
            {activityOpen && <div className="identify-status compact-activity">
              <div className="identify-status-title">{identifyBusy ? (searchProvider === "GCD" ? "Searching GCD..." : "Searching ComicVine...") : identifyError ? "Identification needs attention" : "Search activity"}</div>
              <div className="identify-progress"><span className={identifyBusy ? "progress-indeterminate" : ""} /></div>
              <div className="identify-log" role="log" aria-live="polite">{identifyLog.map((line, index) => <p key={index}>{line}</p>)}</div>
            </div>}
            {identifyError && <p className="error-message" role="alert">{identifyError}</p>}
            <div className="identify-stage-content">
              {identifyStage === "series" && <>
                <div className="identify-stage-heading"><div><p className="eyebrow">STEP 1</p><h3>{searchProvider === "GCD" ? "Search GCD catalog" : "Choose the correct series"}</h3><span>{searchProvider === "GCD" ? "Full-text issue matches from the Grand Comics Database." : "Compare cover art, publisher, year, issue count, and match evidence."}</span></div><div className="result-layout-toggle"><button className={resultLayout === "grid" ? "active" : ""} onClick={() => setResultLayout("grid")}>Covers</button><button className={resultLayout === "list" ? "active" : ""} onClick={() => setResultLayout("list")}>List</button></div></div>
                {searchProvider === "ComicVine" ? (<div className="series-search-actions"><form className="series-search-form" onSubmit={(event) => { event.preventDefault(); void rerunSeriesSearch(); }}><label htmlFor="series-search-query">ComicVine search</label><input id="series-search-query" value={seriesSearchQuery} onChange={(event) => setSeriesSearchQuery(event.target.value)} placeholder="Enter series title" /><button className="secondary-button" type="submit" disabled={identifyBusy || !seriesSearchQuery.trim()}><Search size={14} /> Re-search</button></form><button className="secondary-button gcd-search-switch" type="button" onClick={enterGcdSearch} disabled={identifyBusy || gcdStatusLoading || !gcdAvailable} title={gcdStatusMessage}><Database size={14} /> {gcdStatusLoading ? "Checking GCD..." : "Search GCD"}</button></div><p className={gcdAvailable ? "gcd-status available" : "gcd-status unavailable"} role="status">{gcdStatusMessage}</p>) : (<form className="series-search-form gcd-search-form" onSubmit={(event) => { event.preventDefault(); void submitGcdSearch(); }}><label htmlFor="gcd-search-query">GCD search</label><input id="gcd-search-query" value={gcdSearchQuery} onChange={(event) => setIdentifyField("gcdSearchQuery", event.target.value)} placeholder="Search GCD, e.g. Batman Daylight" /><button className="secondary-button" type="submit" disabled={identifyBusy || !gcdSearchQuery.trim()}><Search size={14} /> Search GCD</button><button className="text-button" type="button" onClick={() => { setIdentifyField("searchProvider", "ComicVine"); setSeriesCandidates([]); }}>Back to ComicVine</button></form>)}
                <div className={resultLayout === "grid" ? "series-result-grid" : "series-result-list"}>
                  {seriesCandidates.map((candidate) => { const volume = candidate.volume; const isGcd = candidate.provider === "GCD"; const gcdIssue = volume.gcdCandidate?.issue; const selected = selectedVolume?.id === volume.id; const publisher = isGcd ? (volume.publisher || "Publisher unknown") : (volume.publisher?.name ?? volume.publisher ?? "Publisher unknown"); return <button key={String(volume.id)} className={"series-result-card" + (selected ? " selected" : "")} onClick={() => isGcd ? selectGcdCandidate(candidate) : void loadIssuesForVolume(volume)}><img src={gcdIssue?.cover ?? volume.image?.medium_url ?? volume.image?.small_url ?? volume.image?.thumb_url ?? ""} alt="" /><span className="series-result-copy"><strong>{volume.name}{isGcd && gcdIssue?.title ? " · " + gcdIssue.title : ""}</strong><small>{volume.start_year || (gcdIssue?.publication_date ?? "").slice(0, 4) || "Year unknown"} · {publisher}</small><small>{isGcd ? "GCD catalog record" : (volume.count_of_issues ?? "?") + " issues · ComicVine #" + volume.id}</small><small className="series-evidence">{candidate.evidence?.filter((e: any) => e.score !== 0).map((e: any) => e.explanation).join(" ")}</small></span><span className="candidate-score">{isGcd ? "GCD" : candidate.score + " pts"}</span></button>; })}
                </div>
                {!seriesCandidates.length && <p className="muted">{identifyBusy ? (searchProvider === "GCD" ? "Searching GCD..." : "Waiting for ComicVine results...") : searchProvider === "GCD" ? "No GCD results yet. Enter a search phrase above." : "No ComicVine results yet."}</p>}
              </>}
              {identifyStage === "issues" && <>
                <div className="identify-stage-heading"><div><p className="eyebrow">STEP 2</p><h3>{selectedVolume?.name ?? "Select a series"}</h3><span>{selectedVolume ? "Verified issue records from this selected series only." : "Choose a series to continue."}</span></div><div className="result-layout-toggle"><button className={resultLayout === "grid" ? "active" : ""} onClick={() => setResultLayout("grid")}>Covers</button><button className={resultLayout === "list" ? "active" : ""} onClick={() => setResultLayout("list")}>List</button></div></div>
                {selectedVolume && <form className="issue-search-form" onSubmit={(event) => { event.preventDefault(); void loadIssuesForVolume(selectedVolume, issueSearchNumber); }}><label htmlFor="issue-number-search">Provider issue number</label><input id="issue-number-search" value={issueSearchNumber} onChange={(event) => setIssueSearchNumber(event.target.value)} placeholder="e.g. 23" /><button className="secondary-button" type="submit" disabled={identifyBusy}>Find issue</button></form>}
                {collectedRangeHint && <p className="collected-range-hint">The embedded Number is a collected-issue range, separate from the provider publication issue number.</p>}
                <div className={resultLayout === "grid" ? "issue-result-grid" : "issue-result-list"}>
                  {issueCandidates.map((candidate) => { const issue = candidate.issue; const selected = selectedIssue?.id === issue.id; return <button key={issue.id} className={"issue-result-card" + (selected ? " selected" : "")} onClick={() => { setSelectedIssue(issue); setIdentifyStage("review"); }}><img src={issue.image?.medium_url ?? issue.image?.small_url ?? issue.image?.thumb_url ?? ""} alt="" /><span><strong>#{issue.issue_number ?? "?"}{issue.name ? " · " + issue.name : ""}</strong><small>{issue.cover_date ?? "Date unknown"}</small><small>ComicVine issue #{issue.id}</small><small className="series-evidence">{candidate.evidence?.map((e: any) => e.explanation).join(" ") || "Compare the cover and publication details."}</small></span>{selected && <CheckCircle2 size={17} className="file-valid" />}</button>; })}
                </div>
                {!issueCandidates.length && <p className="muted">{selectedVolume ? (identifyBusy ? "Checking this series for the requested issue..." : issueSearchNumber.trim() ? "No matching issue number was found in this selected series. Try another issue number or review the selected series." : "No issue records are available for this series.") : "Select a series above to continue."}</p>}
              </>}
              {identifyStage === "review" && selectedIssue && selectedVolume && <>
                <div className="identify-stage-heading"><div><p className="eyebrow">STEP 3</p><h3>Review candidate match</h3><span>Compare the local cover and selected provider record before using this match.</span></div></div>
                <div className="review-cover-pair"><div><span>Your comic</span><img src={activeResult ? "/api/comics/cover-preview?path=" + encodeURIComponent(activeResult.path) : ""} alt="Local comic cover" /></div><div><span>{selectedVolume.provider === "GCD" ? "GCD candidate" : "ComicVine candidate"}</span><img src={selectedVolume.provider === "GCD" ? (selectedIssue.cover ?? "") : (selectedIssue.image?.medium_url ?? selectedIssue.image?.small_url ?? selectedIssue.image?.thumb_url ?? "")} alt="Selected provider issue cover" /></div></div>
                <div className="review-match-facts"><strong>{selectedVolume.name} #{selectedIssue.number ?? selectedIssue.issue_number ?? "?"}{selectedIssue.title ? " · " + selectedIssue.title : ""}</strong><span>{selectedVolume.publisher?.name ?? selectedVolume.publisher ?? "Publisher unknown"} · {selectedIssue.cover_date ?? "Date unknown"}</span><span>{selectedVolume.provider === "GCD" ? "GCD record " + selectedVolume.gcdCandidate?.source_url : "Volume ID " + selectedVolume.id + " · Issue ID " + selectedIssue.id}</span></div>
                <p className="review-safety-note">This adds a proposal to the workspace only. The comic archive is not modified.</p>
              </>}
            </div>
            <footer className="modal-footer identify-footer">
              <span>{identifyStage === "series" ? seriesCandidates.length + (searchProvider === "GCD" ? " GCD candidates" : " ComicVine candidates") : identifyStage === "issues" ? issueCandidates.length + " issue candidates in selected series" : selectedVolume?.provider === "GCD" ? "Ready to propose GCD record" : "Ready to propose issue ID " + selectedIssue?.id}</span>
              <button className="secondary-button" onClick={cancelIdentification}>Cancel</button>
              {identifyStage === "issues" && <button className="secondary-button" onClick={() => setIdentifyStage("series")}>Back to series</button>}
              {identifyStage === "review" && <button className="secondary-button" onClick={() => setIdentifyStage("issues")}>Back to issues</button>}
              {identifyStage === "issues" && <button className="primary-button" disabled={!selectedIssue} onClick={() => setIdentifyStage("review")}>Review match</button>}
              {identifyStage === "review" && <button className="primary-button" disabled={!selectedVolume || !selectedIssue || identifyBusy} onClick={applyIdentifiedMatch}>Use this match</button>}
            </footer>
          </section>
        </div>
      )}

      {pickerMode && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setPickerMode(null); }}>
          <section className="detail-modal picker-modal" role="dialog" aria-modal="true" aria-labelledby="picker-title">
            <header className="modal-header">
              <div><p className="eyebrow">MAPPED COMIC DIRECTORY</p><h2 id="picker-title">{pickerMode === "files" ? "Open files" : "Open directory"}</h2><p className="modal-subtitle">Browsing inside the mapped /comics directory. CBZ metadata saves overwrite in place.</p></div>
              <button className="icon-button" aria-label="Close file picker" onClick={() => setPickerMode(null)}><X size={19} /></button>
            </header>
            <div className="picker-location"><button onClick={() => void browseTo(".")}>Comics root</button><span>/</span><strong>{pickerPath === "." ? " " : pickerPath}</strong></div>
            <div className="picker-toolbar">
              <button className="secondary-button" onClick={() => pickerBrowse?.parent && void browseTo(pickerBrowse.parent)} disabled={!pickerBrowse?.parent || pickerLoading}><ChevronLeft size={15} /> Parent</button>
              <button className="secondary-button" onClick={() => void browseTo(pickerPath)} disabled={pickerLoading}><RefreshCw size={14} /> Refresh</button>
            </div>
            {pickerError && <p className="error-message picker-error" role="alert">{pickerError}</p>}
            <div className="picker-list">
              {pickerLoading ? <p className="muted browser-message">Loading mapped directory...</p> : pickerBrowse?.entries.length ? pickerBrowse.entries.map((entry) => (
                <div className="file-row" key={entry.path}>
                  {entry.kind === "directory" ? (
                    <><Folder size={18} className="folder-icon" /><button className="entry-name folder-link" onClick={() => void browseTo(entry.path)}>{entry.name}</button><span className="entry-size">Folder</span></>
                  ) : pickerMode === "files" ? (
                    <><input type="checkbox" aria-label={"Select " + entry.name} checked={pickerSelection.includes(entry.path)} onChange={() => togglePickerFile(entry.path)} /><FileArchive size={18} className="file-icon" /><span className="entry-name">{entry.name}</span><span className="entry-size">{formatSize(entry.size_bytes)}</span></>
                  ) : <><span className="folder-spacer" /><FileArchive size={18} className="file-icon" /><span className="entry-name muted">{entry.name}</span></>}
                </div>
              )) : <p className="muted browser-message">No folders or supported comic files found here.</p>}
            </div>
            {pickerBrowse?.truncated && <p className="muted picker-hint">Showing the first 1,000 entries. Open a subfolder to narrow the list.</p>}
            <footer className="modal-footer picker-footer">
              <span>{pickerMode === "files" ? pickerSelection.length + " file(s) selected" : "Current folder: " + (pickerPath === "." ? "Comics root" : pickerPath)}</span>
              {pickerMode === "files" ? (
                <button className="primary-button" disabled={!pickerSelection.length || inspecting} onClick={() => void inspectPaths(pickerSelection)}>{inspecting ? "Inspecting..." : "Open selected files"}</button>
              ) : (
                <button className="primary-button" disabled={pickerLoading || inspecting} onClick={() => void inspectDirectory()}>{inspecting ? "Inspecting..." : "Open this directory"}</button>
              )}
            </footer>
          </section>
        </div>
      )}

      {cacheOpen && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setCacheOpen(false); }}>
          <section className="detail-modal cache-modal" role="dialog" aria-modal="true" aria-labelledby="cache-title">
            <header className="modal-header">
              <div><p className="eyebrow">APPLICATION STORAGE</p><h2 id="cache-title">Cache management</h2><p className="modal-subtitle">Temporary provider data and generated cover thumbnails. Comic files and application settings are never deleted here.</p></div>
              <button className="icon-button" aria-label="Close cache settings" onClick={() => setCacheOpen(false)}><X size={19} /></button>
            </header>
            <div className="modal-content">
              {cacheError && <p className="error-message" role="alert">{cacheError}</p>}
              {cacheStats ? (
                <>
                  <div className="cache-summary">
                    <div><span>Cache size</span><strong>{formatSize(cacheStats.total_bytes)}</strong></div>
                    <div><span>Entries</span><strong>{cacheStats.total_entries}</strong></div>
                    <div><span>Maximum size</span><strong>{formatSize(cacheStats.max_bytes)}</strong></div>
                  </div>
                  <p className="cache-location">SQLite database: {cacheStats.database}<br />Last cleanup: {cacheStats.last_cleanup_at ? new Date(cacheStats.last_cleanup_at).toLocaleString() : "Not yet run"}</p>
                  <div className="cache-category-list">
                    {Object.entries(cacheStats.categories).map(([category, info]) => (
                      <div className="cache-category" key={category}>
                        <div><strong>{category.replace(/_/g, " ")}</strong><span>{info.entries} entries · {formatSize(info.bytes)} · {info.retention_days} day retention</span></div>
                        <button className="secondary-button" disabled={cacheBusy || info.entries === 0} onClick={() => void runCacheAction("/api/cache/" + category, "DELETE")}>Clear</button>
                      </div>
                    ))}
                  </div>
                </>
              ) : <p className="muted">{cacheBusy ? "Loading cache information..." : "Cache information is unavailable."}</p>}
            </div>
            <footer className="modal-footer cache-footer">
              <button className="secondary-button" disabled={cacheBusy} onClick={() => void runCacheAction("/api/cache/cleanup", "POST")}>{cacheBusy ? "Working..." : "Run cleanup now"}</button>
              <button className="secondary-button danger-button" disabled={cacheBusy || !cacheStats?.total_entries} onClick={() => { if (window.confirm("Clear all ComicSmith cache entries? Comic files, settings, and backups will not be affected.")) void runCacheAction("/api/cache", "DELETE"); }}>Clear all cache</button>
              <button className="secondary-button" onClick={() => setCacheOpen(false)}>Close</button>
            </footer>
          </section>
        </div>
      )}
    </main>
  );
}
