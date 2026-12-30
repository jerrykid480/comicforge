import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type TouchEvent } from "react";
import { ArrowRightLeft, BookOpen, CheckCircle2, ChevronLeft, ChevronRight, Database, FileArchive, FilePlus2, Filter, Folder, FolderOpen, Info, ListChecks, ListX, Menu, Pencil, Play, RefreshCw, Repeat, Save, Search, Tag, X } from "lucide-react";
import ActivityCenter from "./activity/ActivityCenter";
import { AUTO_RUN_WORKSPACE_MENU_OPTIONS, BULK_EDIT_WORKSPACE_MENU_OPTIONS, EDIT_WORKSPACE_MENU_OPTIONS, MAIN_WORKSPACE_MENU_OPTIONS, MENU_OPTION_LIBRARY, MORE_MENU_PRESENTATION, MORE_MENU_MARKER, MOVE_WORKSPACE_MENU_OPTIONS, RENAME_WORKSPACE_MENU_OPTIONS, getResponsiveWorkspaceMenu, type MenuEntry, type MenuOption, type MenuOptionId } from "./navigation/menuOptionLibrary";
import { createMenuActionRegistry, dispatchMenuAction } from "./navigation/menuActionRegistry";
import { createMenuContextHistory } from "./navigation/menuContextHistory";
import { ActivityProvider, useActivity } from "./activity/ActivityContext";
import MetadataEditor from "./MetadataEditor";
import MoveWorkspace from "./MoveWorkspace";
import StartButton from "./components/actions/StartButton";
import BulkMetadataEditor from "./BulkMetadataEditor";
import AutoRunModal from "./AutoRunModal";
import { fetchComicVineIssueMetadata, identifyCrossVolume, loadComicVineIssues, searchComicVineSeries } from "./shared/comicVineApi";
import ConfirmDialog from "./ConfirmDialog";
import type { ComicInspection as Inspection } from "./shared/comicTypes";
import { clearPageNames, getPageNames, movePageNames, storePageNames } from "./shared/inspectionStore";
import { useAppContract } from "./shared/appContract";
import { useMetadataFieldContract } from "./shared/metadataContract";
import { applyComicEdit, buildComicSavePayload, createComicRecord, getComicRecordChangeDiagnostics, hasComicRecordChanges, rebaseComicRecord, updateComicRecordPath, type ComicRecord } from "./shared/comicRecord";
import { summarizeAutomaticMigrations } from "./activity/metadataMigrationActivity";


type ComicVineRateWait = { resource: string; wait_seconds: number } | null;
type ApiStatus = { name: string; product_name: string; application_id: string; version: string; phase: string; comicinfo_schema_version: string };
type Entry = { name: string; path: string; kind: "directory" | "file"; size_bytes?: number };
type BrowseResult = { path: string; parent: string | null; session_id: string; entries: Entry[]; offset: number; limit: number; total: number; has_more: boolean; truncated: boolean };
type InspectionContext = Omit<Inspection, "metadata">;
type InspectionResult = { path: string; ok: boolean; inspection?: InspectionContext; error?: string; record?: ComicRecord };
type InspectionResponse = { path: string; ok: boolean; inspection?: Inspection; error?: string };
type RepairPromptItem = { path: string; repair_types: string[] };
type IdentifiedMatch = { volume: any; issue: any; metadata: Record<string, string>; selectedFields: string[]; enrichmentError?: string };
type CacheStats = { total_entries: number; total_bytes: number; database_bytes: number; max_bytes: number; database: string; last_cleanup_at?: string | null; categories: Record<string, { entries: number; bytes: number; retention_days: number; next_expiry?: string }> };
type PickerMode = "files" | "directory" | null;
type MenuContext = "main" | "edit" | "edit-tags";
type PendingOpenRequest = { kind: "files"; paths: string[] } | { kind: "directory" };

type IdentifySessionState = {
  sessionId: number; comicPath: string | null; open: boolean; busy: boolean;
  error: string | null; stage: "series" | "issues" | "review";
  resultLayout: "grid" | "list"; seriesSearchQuery: string;
  seriesFilterOpen: boolean; seriesFilterQuery: string;
  seriesCandidates: any[]; previouslyTaggedCandidate: any | null; issueCandidates: any[]; selectedVolume: any | null;
  selectedIssue: any | null; savedIssueId: number | null; issueSearchNumber: string;
  collectedRangeHint: boolean;
};

function createIdentifySession(sessionId = 0, comicPath: string | null = null): IdentifySessionState {
  return {
    sessionId, comicPath, open: false, busy: false, error: null,
    stage: "series", resultLayout: "grid", seriesSearchQuery: "",
    seriesFilterOpen: false, seriesFilterQuery: "",
    seriesCandidates: [], previouslyTaggedCandidate: null, issueCandidates: [], selectedVolume: null, selectedIssue: null,
    savedIssueId: null, issueSearchNumber: "", collectedRangeHint: false,
  };
}

function formatSize(bytes = 0) {
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + " KiB";
  return (bytes / (1024 * 1024)).toFixed(1) + " MiB";
}

function formatDiagnosticValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "(empty)";
  if (typeof value === "object") return JSON.stringify(value, null, 2);
  return String(value);
}

function AppContent() {
  const { contract: applicationContract } = useAppContract();
  const { contract: metadataFieldContract } = useMetadataFieldContract();
  const maxBulkComicItems = applicationContract.limits.max_bulk_comic_items;
  const { startActivity, updateActivity, finishActivity } = useActivity();
  const [isDesktop, setIsDesktop] = useState(() => typeof window !== "undefined" && window.matchMedia("(min-width: 681px)").matches);
  const [workspaceMenuVisibleCount, setWorkspaceMenuVisibleCount] = useState<number>(MAIN_WORKSPACE_MENU_OPTIONS.length);
  const desktopWorkspaceNavRef = useRef<HTMLElement | null>(null);
  const mobileWorkspaceNavRef = useRef<HTMLElement | null>(null);
  const desktopWorkspaceMeasureRef = useRef<HTMLDivElement | null>(null);
  const mobileWorkspaceMeasureRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    const updateViewport = () => setIsDesktop(window.matchMedia("(min-width: 681px)").matches);
    window.addEventListener("resize", updateViewport);
    return () => window.removeEventListener("resize", updateViewport);
  }, []);
  const [apiStatus, setApiStatus] = useState<ApiStatus | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [pickerMode, setPickerMode] = useState<PickerMode>(null);
  const [pickerBrowse, setPickerBrowse] = useState<BrowseResult | null>(null);
  const [pickerPath, setPickerPath] = useState(".");
  const [pickerOffset, setPickerOffset] = useState(0);
  const [selectedResultsPage, setSelectedResultsPage] = useState(0);
  const selectedResultsPageSize = 100;
  const [pickerSelection, setPickerSelection] = useState<string[]>([]);
  const [pickerLoading, setPickerLoading] = useState(false);
  const [pickerError, setPickerError] = useState<string | null>(null);
  const [results, setResults] = useState<InspectionResult[]>([]);
  const resultsRef = useRef(results);
  resultsRef.current = results;
  const [activePageNames, setActivePageNames] = useState<string[]>([]);
  const [activeResultPath, setActiveResultPath] = useState<string | null>(null);
  const [loadedCoverPath, setLoadedCoverPath] = useState<string | null>(null);
  const [coverPreviewRevision, setCoverPreviewRevision] = useState(0);
  const [failedCoverPath, setFailedCoverPath] = useState<string | null>(null);
  const [coverLightboxOpen, setCoverLightboxOpen] = useState(false);
  const [inspecting, setInspecting] = useState(false);
  const [mobileFilesOpen, setMobileFilesOpen] = useState(false);
  const mobileFileDrawerTouchStartRef = useRef<{ x: number; y: number } | null>(null);
  const [mobileNavActive, setMobileNavActive] = useState<"home" | "edit">("edit");
  const [editTagsMenuOpen, setEditTagsMenuOpen] = useState(false);
  const [desktopSection, setDesktopSection] = useState<"edit" | "auto-run" | "bulk-edit" | "rename" | "move">("edit");
  const activeWorkspaceMenuOptions: readonly MenuEntry[] = mobileNavActive === "edit"
    ? EDIT_WORKSPACE_MENU_OPTIONS
    : desktopSection === "auto-run" ? AUTO_RUN_WORKSPACE_MENU_OPTIONS
      : desktopSection === "bulk-edit" ? BULK_EDIT_WORKSPACE_MENU_OPTIONS
        : desktopSection === "rename" ? RENAME_WORKSPACE_MENU_OPTIONS
          : desktopSection === "move" ? MOVE_WORKSPACE_MENU_OPTIONS
            : MAIN_WORKSPACE_MENU_OPTIONS;
  useLayoutEffect(() => {
    const nav = isDesktop ? desktopWorkspaceNavRef.current : mobileWorkspaceNavRef.current;
    const measure = isDesktop ? desktopWorkspaceMeasureRef.current : mobileWorkspaceMeasureRef.current;
    if (!nav || !measure || editTagsMenuOpen) return;
    const activeOptions = activeWorkspaceMenuOptions;
    const markerIndex = activeOptions.indexOf(MORE_MENU_MARKER);
    const measurableOptions = (markerIndex >= 0 ? activeOptions.slice(0, markerIndex) : activeOptions) as readonly MenuOption[];
    const hasForcedOverflow = markerIndex >= 0 && markerIndex < activeOptions.length - 1;
    const updateVisibleCount = () => {
      const navStyle = window.getComputedStyle(nav);
      const availableWidth = Math.max(0, nav.clientWidth - (Number.parseFloat(navStyle.paddingLeft) || 0) - (Number.parseFloat(navStyle.paddingRight) || 0));
      const optionWidths = Array.from(measure.querySelectorAll<HTMLElement>("[data-workspace-option]")).map((element) => element.getBoundingClientRect().width);
      const moreWidth = measure.querySelector<HTMLElement>("[data-workspace-more]")?.getBoundingClientRect().width ?? 0;
      if (optionWidths.length !== measurableOptions.length || !moreWidth) return;
      const gap = isDesktop ? Number.parseFloat(navStyle.columnGap) || 0 : 0;
      const fits = (count: number, includeMore: boolean) => {
        const widths = optionWidths.slice(0, count);
        if (includeMore) widths.push(moreWidth);
        if (!widths.length) return true;
        const requiredWidth = isDesktop
          ? widths.reduce((total, width) => total + width, 0) + gap * Math.max(0, widths.length - 1)
          : Math.max(...widths) * widths.length;
        return requiredWidth <= availableWidth + 1;
      };
      let visibleCount: number = optionWidths.length;
      if (hasForcedOverflow ? !fits(visibleCount, true) : !fits(visibleCount, false)) {
        visibleCount = 0;
        const lastCount = hasForcedOverflow ? optionWidths.length : optionWidths.length - 1;
        for (let count = 1; count <= lastCount; count += 1) if (fits(count, true)) visibleCount = count;
        if (visibleCount === 0) visibleCount = 1;
      }
      setWorkspaceMenuVisibleCount((current) => current === visibleCount ? current : visibleCount);
    };
    const observer = new ResizeObserver(updateVisibleCount);
    observer.observe(nav);
    observer.observe(measure);
    measure.querySelectorAll<HTMLElement>("[data-workspace-option], [data-workspace-more]")
      .forEach((element) => observer.observe(element));
    updateVisibleCount();
    return () => observer.disconnect();
  }, [isDesktop, activeWorkspaceMenuOptions, editTagsMenuOpen]);
  const [editSaveRequest, setEditSaveRequest] = useState(0);
  const [menuContextHistory] = useState(() => createMenuContextHistory<MenuContext>("edit"));

  function applyMenuContext(context: MenuContext) {
    setMobileNavActive(context === "main" ? "home" : "edit");
    setEditTagsMenuOpen(context === "edit-tags");
  }

  function navigateMenuContext(context: MenuContext, rememberPrevious = true) {
    if (rememberPrevious) menuContextHistory.navigate(context);
    else menuContextHistory.replace(context);
    applyMenuContext(context);
  }

  function navigateBackMenuContext() {
    if (identifyOpen) {
      cancelIdentification();
      navigateMenuContext("edit", false);
      setMobileFilesOpen(false);
      return;
    }
    const previous = menuContextHistory.back("main");
    applyMenuContext(previous);
    setMobileFilesOpen(previous === "main");
  }
  const [tagsActionRequest, setTagsActionRequest] = useState<{ id: number; action: "clear" | "delete" | "reject" } | null>(null);
  const [moreMenuOpen, setMoreMenuOpen] = useState(false);
  const [recursiveFolderInspection, setRecursiveFolderInspection] = useState(false);
  const [saveFlash, setSaveFlash] = useState(false);
  const [bulkSelection, setBulkSelection] = useState<Set<string>>(() => new Set());
  const [bulkEditOpen, setBulkEditOpen] = useState(false);
  const [autoRunOpen, setAutoRunOpen] = useState(false);
  const [autoRunRunning, setAutoRunRunning] = useState(false);
  const [workspaceStartRequest, setWorkspaceStartRequest] = useState(0);
  const [workspaceRefreshRequest, setWorkspaceRefreshRequest] = useState(0);
  const [workspaceStartDisabled, setWorkspaceStartDisabled] = useState(true);
  const [workspaceRefreshDisabled, setWorkspaceRefreshDisabled] = useState(true);
  const [activeWorkspaceOperations, setActiveWorkspaceOperations] = useState<Set<string>>(() => new Set());
  const [autoRunStatuses, setAutoRunStatuses] = useState<Record<string, string>>({});
  const [savingAllPending, setSavingAllPending] = useState(false);
  const [pendingOpenRequest, setPendingOpenRequest] = useState<PendingOpenRequest | null>(null);
  const [pendingSelectionPath, setPendingSelectionPath] = useState<string | null>(null);
  const [changeDiagnosticPath, setChangeDiagnosticPath] = useState<string | null>(null);
  const [confirmDialog, setConfirmDialog] = useState<"clear-cache" | "rename" | null>(null);
  const [repairPrompt, setRepairPrompt] = useState<RepairPromptItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settingsTab, setSettingsTab] = useState<"cache" | "renaming" | "inspection">("cache");
  const [autoRepair, setAutoRepair] = useState(false);
  const [autoRepairSaving, setAutoRepairSaving] = useState(false);
  const [autoRepairError, setAutoRepairError] = useState<string | null>(null);
  const [comicVineSearchIncludeTitle, setComicVineSearchIncludeTitle] = useState(true);
  const [comicVineMatchToOfficialSeries, setComicVineMatchToOfficialSeries] = useState(false);
  const [comicVineMatchDestinationSaving, setComicVineMatchDestinationSaving] = useState(false);
  const [comicVineMatchDestinationError, setComicVineMatchDestinationError] = useState<string | null>(null);
  const [comicVineSearchTitleSaving, setComicVineSearchTitleSaving] = useState(false);
  const [comicVineSearchPreferenceError, setComicVineSearchPreferenceError] = useState<string | null>(null);
  const [comicVineSearchOptionsOpen, setComicVineSearchOptionsOpen] = useState(false);
  const comicVineSearchOptionsRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    if (!moreMenuOpen) return;
    const closeOnOutsidePointer = (event: PointerEvent) => {
      if (!(event.target as HTMLElement).closest(".workspace-more-container")) setMoreMenuOpen(false);
    };
    const closeOnEscape = (event: KeyboardEvent) => { if (event.key === "Escape") setMoreMenuOpen(false); };
    document.addEventListener("pointerdown", closeOnOutsidePointer);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutsidePointer);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [moreMenuOpen]);
  useEffect(() => { setMoreMenuOpen(false); }, [isDesktop]);
  useEffect(() => {
    if (!comicVineSearchOptionsOpen) return;
    const closeOnOutsidePointer = (event: PointerEvent) => {
      if (!comicVineSearchOptionsRef.current?.contains(event.target as Node)) setComicVineSearchOptionsOpen(false);
    };
    const closeOnEscape = (event: KeyboardEvent) => { if (event.key === "Escape") setComicVineSearchOptionsOpen(false); };
    document.addEventListener("pointerdown", closeOnOutsidePointer);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutsidePointer);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [comicVineSearchOptionsOpen]);

  const [renameOpen, setRenameOpen] = useState(false);
  const [renameFormatEditorOpen, setRenameFormatEditorOpen] = useState(false);
  const [renameFormat, setRenameFormat] = useState(applicationContract.rename.default_format);
  const [issuePadding, setIssuePadding] = useState(String(applicationContract.rename.default_issue_padding));
  const [volumePadding, setVolumePadding] = useState(String(applicationContract.rename.default_volume_padding));
  const [renameJobFormat, setRenameJobFormat] = useState(applicationContract.rename.default_format);
  const [renameJobIssuePadding, setRenameJobIssuePadding] = useState(String(applicationContract.rename.default_issue_padding));
  const [renameJobVolumePadding, setRenameJobVolumePadding] = useState(String(applicationContract.rename.default_volume_padding));
  const [renameSettingsLoaded, setRenameSettingsLoaded] = useState(false);
  const renameSettingsAutosaveInitializedRef = useRef(false);
  const [renameSettingsStatus, setRenameSettingsStatus] = useState<"loading" | "saving" | "saved" | "error">("loading");
  const [renamePreview, setRenamePreview] = useState<any[]>([]);
  const [renameFilenameOverrides, setRenameFilenameOverrides] = useState<Record<string, string>>({});
  const [renameBusy, setRenameBusy] = useState(false);
  const [renameError, setRenameError] = useState<string | null>(null);
  const [renameExample, setRenameExample] = useState("Generating example...");
  const [cacheStats, setCacheStats] = useState<CacheStats | null>(null);
  const [cacheBusy, setCacheBusy] = useState(false);
  const [cacheError, setCacheError] = useState<string | null>(null);
  const [identifySession, setIdentifySession] = useState<IdentifySessionState>(() => createIdentifySession());
  const [comicVineRateWait, setComicVineRateWait] = useState<ComicVineRateWait>(null);
  const identifyOpen = identifySession.open;
  const identifyBusy = identifySession.busy;
  const identifyError = identifySession.error;
  const identifyStage = identifySession.stage;
  const resultLayout = identifySession.resultLayout;
  const seriesSearchQuery = identifySession.seriesSearchQuery;
  const seriesFilterOpen = identifySession.seriesFilterOpen;
  const seriesFilterQuery = identifySession.seriesFilterQuery;
  const seriesCandidates = identifySession.seriesCandidates;
  const previouslyTaggedCandidate = identifySession.previouslyTaggedCandidate;
  const issueCandidates = identifySession.issueCandidates;
  const selectedVolume = identifySession.selectedVolume;
  const selectedIssue = identifySession.selectedIssue;
  const savedIssueId = identifySession.savedIssueId;
  const issueSearchNumber = identifySession.issueSearchNumber;
  const collectedRangeHint = identifySession.collectedRangeHint;

  useEffect(() => {
    if (!identifyBusy) {
      setComicVineRateWait(null);
      return;
    }
    let active = true;
    const refreshRateWait = async () => {
      try {
        const response = await fetch("/api/providers/comicvine/status");
        if (!response.ok) return;
        const payload = await response.json();
        if (active) setComicVineRateWait(payload.rate_limit_wait ?? null);
      } catch {
        // The active Identify request remains authoritative if status polling fails.
      }
    };
    void refreshRateWait();
    const interval = window.setInterval(() => { void refreshRateWait(); }, 1000);
    return () => {
      active = false;
      window.clearInterval(interval);
    };
  }, [identifyBusy]);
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
  const setIdentifyStage = (value: IdentifySessionState["stage"]) => setIdentifyField("stage", value);
  const setResultLayout = (value: IdentifySessionState["resultLayout"]) => setIdentifyField("resultLayout", value);
  const setSeriesSearchQuery = (value: string) => setIdentifyField("seriesSearchQuery", value);
  const setSeriesFilterOpen = (value: boolean) => setIdentifyField("seriesFilterOpen", value);
  const setSeriesFilterQuery = (value: string) => setIdentifyField("seriesFilterQuery", value);
  const setSeriesCandidates = (value: any[]) => setIdentifyField("seriesCandidates", value);
  const setPreviouslyTaggedCandidate = (value: any | null) => setIdentifyField("previouslyTaggedCandidate", value);
  const setIssueCandidates = (value: any[]) => setIdentifyField("issueCandidates", value);
  const setSelectedVolume = (value: any | null) => setIdentifyField("selectedVolume", value);
  const setSelectedIssue = (value: any | null) => setIdentifyField("selectedIssue", value);
  const setSavedIssueId = (value: number | null) => setIdentifyField("savedIssueId", value);
  const setCollectedRangeHint = (value: boolean) => setIdentifyField("collectedRangeHint", value);
  const [identifiedMatches, setIdentifiedMatches] = useState<Record<string, IdentifiedMatch>>({});
  const identifyAbortRef = useRef<AbortController | null>(null);
  const identifySessionIdRef = useRef(0);
  const identifyActivityIdRef = useRef<string | null>(null);
  const identifyLogRef = useRef<string[]>([]);
  const activeResult = results.find((item) => item.path === activeResultPath) ?? results[0] ?? null;
  const normalizedSeriesFilterQuery = seriesFilterQuery.trim().toLocaleLowerCase();
  const filteredSeriesCandidates = normalizedSeriesFilterQuery
    ? seriesCandidates.filter((candidate) => {
      const volume = candidate.volume ?? {};
      const evidence = Array.isArray(candidate.evidence)
        ? candidate.evidence.map((item: any) => item.explanation)
        : [];
      const searchableText = [
        volume.name,
        volume.start_year,
        volume.publisher?.name ?? volume.publisher,
        volume.count_of_issues,
        volume.id,
        candidate.score,
        ...evidence,
      ].filter((value) => value !== null && value !== undefined && value !== "")
        .join(" ")
        .toLocaleLowerCase();
      return searchableText.includes(normalizedSeriesFilterQuery);
    })
    : seriesCandidates;
  useEffect(() => {
    let current = true;
    setActivePageNames([]);
    if (activeResult?.ok && activeResult.inspection) {
      void getPageNames(activeResult.path).then((pages) => {
        if (current) setActivePageNames(pages);
      }).catch((reason) => {
        if (current) setError(reason instanceof Error ? reason.message : "Unable to load comic page names.");
      });
    }
    return () => { current = false; };
  }, [activeResult?.path]);
  const selectedResultsPageCount = Math.max(1, Math.ceil(results.length / selectedResultsPageSize));
  const visibleResults = results.slice(selectedResultsPage * selectedResultsPageSize, (selectedResultsPage + 1) * selectedResultsPageSize);
  function getIdentifyMetadata(result = activeResult) {
    return result?.record?.metadata ?? {};
  }
  function getIdentifySeriesYear(result = activeResult) {
    return result?.record?.seriesYear ?? null;
  }
  function getComicRecord(path: string) {
    return resultsRef.current.find((item) => item.path === path)?.record ?? null;
  }
  function hasPendingMetadata(path: string) {
    const record = getComicRecord(path);
    return Boolean(record && hasComicRecordChanges(record, apiStatus?.product_name ?? "ComicForge"));
  }
  const selectedFileListRef = useRef<HTMLDivElement | null>(null);
  const mobileSwipeStartRef = useRef<{ x: number; y: number } | null>(null);
  const handleMobileEditTouchStart = (event: TouchEvent<HTMLElement>) => {
    if (window.innerWidth > 680 || mobileNavActive !== "edit" || workspaceNavigationLocked || !event.touches.length) {
      mobileSwipeStartRef.current = null;
      return;
    }
    const target = event.target as HTMLElement;
    if (target.closest("input, textarea, select, button, a, [contenteditable='true']")) {
      mobileSwipeStartRef.current = null;
      return;
    }
    for (let element: HTMLElement | null = target; element; element = element.parentElement) {
      const overflowX = getComputedStyle(element).overflowX;
      if (element.scrollWidth > element.clientWidth + 4 && (overflowX === "auto" || overflowX === "scroll")) {
        mobileSwipeStartRef.current = null;
        return;
      }
      if (element.classList.contains("metadata-panel")) break;
    }
    mobileSwipeStartRef.current = { x: event.touches[0].clientX, y: event.touches[0].clientY };
  };
  const handleMobileEditTouchEnd = (event: TouchEvent<HTMLElement>) => {
    const start = mobileSwipeStartRef.current;
    mobileSwipeStartRef.current = null;
    if (!start || !event.changedTouches.length || window.innerWidth > 680 || mobileNavActive !== "edit" || workspaceNavigationLocked) return;
    const dx = event.changedTouches[0].clientX - start.x;
    const dy = event.changedTouches[0].clientY - start.y;
    if (Math.abs(dx) < 60 || Math.abs(dx) < Math.abs(dy) * 1.25) return;
    const currentIndex = results.findIndex((item) => item.path === activeResult?.path);
    const direction = dx < 0 ? 1 : -1;
    let nextIndex = currentIndex + direction;
    while (nextIndex >= 0 && nextIndex < results.length && (!results[nextIndex].ok || !results[nextIndex].inspection)) {
      nextIndex += direction;
    }
    if (nextIndex < 0 || nextIndex >= results.length || nextIndex === currentIndex) return;
    const nextItem = results[nextIndex];
    resetIdentifySession();
    setActiveResultPath(nextItem.path);
    setSelectedResultsPage(Math.floor(nextIndex / selectedResultsPageSize));
    setMobileFilesOpen(false);
    navigateMenuContext("edit", false);
  };
  const renameFormatInputRef = useRef<HTMLInputElement | null>(null);
  const renamePreviewRequestRef = useRef(0);
  const pendingMetadataCount = results.filter((item) => item.record && hasComicRecordChanges(item.record, apiStatus?.product_name ?? "ComicForge")).length;
  const changeDiagnosticItem = changeDiagnosticPath
    ? results.find((item) => item.path === changeDiagnosticPath) ?? null
    : null;
  const changeDiagnostic = changeDiagnosticItem?.record
    ? getComicRecordChangeDiagnostics(changeDiagnosticItem.record, metadataFieldContract?.fields ?? [], apiStatus?.product_name ?? "ComicForge")
    : null;
  const selectedBulkPaths = results
    .filter((item) => item.ok && item.inspection && bulkSelection.has(item.path))
    .map((item) => item.path);
  const selectedBulkCount = selectedBulkPaths.length;
  const selectedBulkPathsKey = selectedBulkPaths.join("\u0000");
  const workspaceNavigationLocked = autoRunRunning || activeWorkspaceOperations.size > 0 || savingAllPending;
  const fileSelectionActionsDisabled = workspaceNavigationLocked || desktopSection === "edit";
  const selectedPendingMetadataCount = selectedBulkPaths.filter(hasPendingMetadata).length;
  const handleWorkspaceOperationBusyChange = useCallback((operationId: string, busy: boolean) => {
    setActiveWorkspaceOperations((current) => {
      const next = new Set(current);
      if (busy) next.add(operationId);
      else next.delete(operationId);
      return next;
    });
  }, []);
  const handleAutoRunRunningChange = useCallback((running: boolean) => setAutoRunRunning(running), []);
  const previousDesktopSection = useRef(desktopSection);
  useEffect(() => {
    if (previousDesktopSection.current === "auto-run" && desktopSection !== "auto-run") {
      setAutoRunStatuses({});
    }
    previousDesktopSection.current = desktopSection;
  }, [desktopSection]);
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const response = await fetch("/api/jobs?limit=100");
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.detail ?? "Could not check active Auto Run jobs.");
        const active = (payload.jobs ?? []).find((job: any) => ["queued", "running"].includes(job.status));
        if (!cancelled && active) {
          setAutoRunRunning(true);
          setDesktopSection("auto-run");
          setAutoRunOpen(true);
          navigateMenuContext("main", false);
        }
      } catch {
        // Auto Run performs its own recovery check when its workspace opens.
      }
    })();
    return () => { cancelled = true; };
  }, []);
  useEffect(() => {
    // Auto Run can be selected before any comics are checked. Open it as soon
    // as the desktop selection becomes valid, rather than leaving the empty
    // state visible after the user selects comics.
    if (isDesktop && desktopSection === "auto-run" && !autoRunOpen
        && selectedBulkCount > 0 && selectedBulkCount <= maxBulkComicItems) {
      setAutoRunOpen(true);
    }
  }, [isDesktop, desktopSection, autoRunOpen, selectedBulkCount, maxBulkComicItems]);

  useEffect(() => {
    // Bulk Edit can be opened before files are selected. Open it when the
    // selection becomes valid, provided none of those files has pending edits.
    if (isDesktop && desktopSection === "bulk-edit" && !bulkEditOpen
        && selectedBulkCount > 0 && selectedPendingMetadataCount === 0) {
      setBulkEditOpen(true);
    }
  }, [isDesktop, desktopSection, bulkEditOpen, selectedBulkCount, selectedPendingMetadataCount]);

  const renameSelectionKey = selectedBulkPaths.join("\\n");
  useEffect(() => {
    // Keep the Rename panel and its preview in sync with every selection change.
    // This also handles adding more comics after the panel has already opened.
    if (!isDesktop || desktopSection !== "rename") return;
    if (selectedBulkCount > 0 && selectedPendingMetadataCount === 0) {
      setRenameOpen(true);
      setRenameError(null);
      void previewRenames();
    }
  }, [isDesktop, desktopSection, selectedBulkCount, selectedPendingMetadataCount, renameSelectionKey, renameJobFormat, renameJobIssuePadding, renameJobVolumePadding]);

  function startSelectedBulkAction(action: "bulk-edit" | "rename" | "auto-run" | "move") {
    if (workspaceNavigationLocked) return;
    if (action === "auto-run") {
      setBulkEditOpen(false);
      setRenameOpen(false);
      setAutoRunStatuses({});
      setAutoRunOpen(selectedBulkCount > 0 && selectedBulkCount <= maxBulkComicItems);
    } else if (action === "bulk-edit") {
      setAutoRunOpen(false);
      setRenameOpen(false);
      setBulkEditOpen(selectedBulkCount > 0 && selectedPendingMetadataCount === 0);
    } else if (action === "rename") {
      setAutoRunOpen(false);
      setBulkEditOpen(false);
      setRenameOpen(selectedBulkCount > 0 && selectedPendingMetadataCount === 0);
      setRenamePreview([]);
      setRenameFilenameOverrides({});
      setRenameError(null);
      if (selectedBulkCount > 0 && selectedPendingMetadataCount === 0) void previewRenames();
    } else {
      setAutoRunOpen(false);
      setBulkEditOpen(false);
      setRenameOpen(false);
    }
  }


  const previousWorkspaceSelectionKey = useRef(selectedBulkPathsKey);
  useEffect(() => {
    const changed = previousWorkspaceSelectionKey.current !== selectedBulkPathsKey;
    previousWorkspaceSelectionKey.current = selectedBulkPathsKey;
    if (isDesktop || !changed) return;
    if (desktopSection === "auto-run") setAutoRunOpen(selectedBulkCount > 0 && selectedBulkCount <= maxBulkComicItems);
    else if (desktopSection === "bulk-edit") setBulkEditOpen(selectedBulkCount > 0 && selectedPendingMetadataCount === 0);
    else if (desktopSection === "rename") {
      const canOpen = selectedBulkCount > 0 && selectedPendingMetadataCount === 0;
      setRenameOpen(canOpen);
      if (canOpen) {
        setRenameError(null);
        void previewRenames();
      }
    }
  }, [isDesktop, selectedBulkPathsKey, desktopSection, selectedBulkCount, selectedPendingMetadataCount, maxBulkComicItems, renameJobFormat, renameJobIssuePadding, renameJobVolumePadding]);

  function returnToEditWorkspace() {
    if (workspaceNavigationLocked) return;
    setWorkspaceStartDisabled(true);
    setWorkspaceRefreshDisabled(true);
    if (identifyOpen) cancelIdentification();
    setDesktopSection("edit");
    navigateMenuContext("edit");
    setMoreMenuOpen(false);
    setMobileFilesOpen(false);
    const selectedPath = selectedBulkPaths.length === 1 ? selectedBulkPaths[0] : null;
    const targetIndex = selectedPath
      ? results.findIndex((item) => item.path === selectedPath)
      : -1;
    const fallbackIndex = targetIndex >= 0 ? targetIndex : results.length ? 0 : -1;
    setActiveResultPath(fallbackIndex >= 0 ? results[fallbackIndex].path : null);
    setSelectedResultsPage(fallbackIndex >= 0 ? Math.floor(fallbackIndex / selectedResultsPageSize) : 0);
    setBulkSelection(new Set());
    setAutoRunOpen(false);
    setBulkEditOpen(false);
    setRenameOpen(false);
  }

  function activateWorkspaceAction(action: "auto-run" | "bulk-edit" | "rename" | "move") {
    setMoreMenuOpen(false);
    setWorkspaceStartDisabled(true);
    setWorkspaceRefreshDisabled(true);
    navigateMenuContext("main", false);
    setMobileFilesOpen(selectedBulkCount === 0);
    setDesktopSection(action);
    startSelectedBulkAction(action);
  }

  const menuActionRegistry = createMenuActionRegistry({
    "navigate-home": () => {
      if (identifyOpen) cancelIdentification();
      setDesktopSection("edit");
      navigateMenuContext("main");
      setMoreMenuOpen(false);
      setMobileFilesOpen(true);
      setActiveResultPath(null);
      setSelectedResultsPage(0);
      setBulkSelection(new Set());
      setAutoRunOpen(false);
      setBulkEditOpen(false);
      setRenameOpen(false);
    },
    "navigate-edit": returnToEditWorkspace,
    "start-identification": () => { void startIdentify(); },
    "open-edit-tags-context": () => navigateMenuContext("edit-tags"),
    "save-active-metadata": () => setEditSaveRequest((current) => current + 1),
    "navigate-back": navigateBackMenuContext,
    "reject-active-metadata-changes": () => {
      setTagsActionRequest((current) => ({ id: (current?.id ?? 0) + 1, action: "reject" }));
      navigateBackMenuContext();
    },
    "clear-active-comicinfo-tags": () => {
      setTagsActionRequest((current) => ({ id: (current?.id ?? 0) + 1, action: "clear" }));
      navigateBackMenuContext();
    },
    "delete-active-comicinfo-xml": () => {
      setTagsActionRequest((current) => ({ id: (current?.id ?? 0) + 1, action: "delete" }));
      navigateBackMenuContext();
    },
    "start-auto-run": () => activateWorkspaceAction("auto-run"),
    "open-bulk-edit": () => activateWorkspaceAction("bulk-edit"),
    "open-rename": () => activateWorkspaceAction("rename"),
    "open-move": () => activateWorkspaceAction("move"),
    "start-active-workspace": () => {
      if (desktopSection === "rename") setConfirmDialog("rename");
      else setWorkspaceStartRequest((current) => current + 1);
    },
    "refresh-active-preview": () => {
      if (desktopSection === "rename") void previewRenames();
      else if (desktopSection === "move") setWorkspaceRefreshRequest((current) => current + 1);
    },
    "open-settings": () => {
      setSettingsOpen(true);
      setSettingsTab("cache");
      void loadCacheStats();
    },
    "toggle-overflow-menu": () => setMoreMenuOpen((open) => !open),
  });

  const runMenuOption = (optionId: MenuOptionId) => {
    dispatchMenuAction(menuActionRegistry, MENU_OPTION_LIBRARY[optionId].actionId);
  };

  function applyComicEditById(
    recordId: string,
    change: { updates: Record<string, unknown>; seriesYear?: string | null; replacementCover?: File | null },
  ) {
    const current = resultsRef.current.find((item) => item.record?.id === recordId)?.record;
    if (!current) throw new Error("The comic record is no longer available.");
    const nextRecord = applyComicEdit(current, change);
    setResults((items) => items.map((item) => item.record?.id === recordId
      ? { ...item, record: applyComicEdit(item.record, change) }
      : item));
    return nextRecord;
  }

  function setComicReplacementCover(recordId: string, replacementCover: File | null) {
    applyComicEditById(recordId, { updates: {}, replacementCover });
  }

  function discardAllComicChanges() {
    setResults((items) => items.map((item) => {
      if (!item.record) return item;
      const seriesYear = item.record.originalMetadata.series_year == null ? null : String(item.record.originalMetadata.series_year);
      return { ...item, record: applyComicEdit(item.record, {
        updates: item.record.originalMetadata, seriesYear, replacementCover: null,
      }) };
    }));
  }

  async function saveComicRecordById(recordId: string, recordOverride?: ComicRecord) {
    const result = results.find((item) => item.record?.id === recordId);
    const record = recordOverride ?? result?.record;
    if (!record || !metadataFieldContract) throw new Error("The comic record or metadata field definitions are unavailable.");
    const updates = buildComicSavePayload(record, metadataFieldContract.fields);
    let response: Response;
    if (record.replacementCover) {
      const form = new FormData();
      form.append("path", record.path);
      form.append("updates", JSON.stringify(updates));
      if (result?.inspection?.cover_entry) form.append("cover_entry", result.inspection.cover_entry);
      form.append("replacement_cover", record.replacementCover);
      if (record.seriesYear) form.append("series_year", record.seriesYear);
      response = await fetch("/api/comics/save-metadata-with-cover", { method: "POST", body: form });
    } else {
      response = await fetch("/api/comics/save-metadata", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path: record.path, updates, series_year: record.seriesYear }),
      });
    }
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail ?? "Unable to save ComicInfo metadata.");
    if (!payload.inspection) throw new Error("Save completed without returning the updated inspection.");
    const nextPath = String(payload.path ?? record.path);
    if (payload.cover_replaced && activeResultPath === record.path) {
      setLoadedCoverPath(null);
      setFailedCoverPath(null);
      setCoverPreviewRevision((current) => current + 1);
    }
    clearIdentifiedMatchForPath(record.path);
    await updateStoredInspection(record.path, nextPath, payload.inspection as Inspection);
    if (nextPath !== record.path) {
      setBulkSelection((current) => {
        const next = new Set(current);
        if (next.delete(record.path)) next.add(nextPath);
        return next;
      });
      if (activeResultPath === record.path) setActiveResultPath(nextPath);
    }
    return { nextPath, payload, coverReplaced: Boolean(payload.cover_replaced) };
  }

  async function saveAllPendingMetadata() {
    if (savingAllPending || pendingMetadataCount < 1) return false;
    setSavingAllPending(true);
    const entries = results.filter((item) => item.record
      && hasComicRecordChanges(item.record, apiStatus?.product_name ?? "ComicForge"));
    const activityId = startActivity("Save All metadata", `Preparing to save ${entries.length} pending comic(s)`);
    let savedCount = 0;
    const failures: string[] = [];
    try {
      for (const [index, item] of entries.entries()) {
        const record = item.record!;
        const filename = record.path.split(/[\\/]/).pop() ?? record.path;
        updateActivity(activityId, {
          progress: Math.round((index / entries.length) * 100),
          message: `Saving ${index + 1} of ${entries.length}: ${filename}`,
        });
        try {
          await saveComicRecordById(record.id);
          savedCount += 1;
        } catch (reason) {
          failures.push(filename + ": " + (reason instanceof Error ? reason.message : "Save failed."));
        }
        updateActivity(activityId, {
          progress: Math.round(((index + 1) / entries.length) * 100),
          message: `Saved ${savedCount} of ${entries.length} comic(s)`,
        });
      }
      const resultMessage = failures.length
        ? `Saved ${savedCount} of ${entries.length} comics, ${failures.length} failed`
        : `Saved all ${savedCount} comic(s) successfully`;
      finishActivity(activityId, failures.length ? "error" : "success", resultMessage, failures.length ? failures.join(" ") : undefined);
      if (savedCount) {
        setSaveFlash(true);
        window.setTimeout(() => setSaveFlash(false), 1100);
      }
      setError(failures.length ? resultMessage + ". " + failures.join(" ") : null);
      return failures.length === 0;
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : "Save All failed.";
      finishActivity(activityId, "error", "Save All failed", message);
      setError(message);
      return false;
    } finally {
      setSavingAllPending(false);
    }
  }

  async function savePendingMetadataForSelection(path: string): Promise<string | null> {
    const record = getComicRecord(path);
    if (!record || !hasComicRecordChanges(record, apiStatus?.product_name ?? "ComicForge") || savingAllPending) return null;
    setSavingAllPending(true);
    setError(null);
    const filename = path.split(/[\\/]/).pop() ?? path;
    const activityId = startActivity("Save metadata", `Saving changes for ${filename}`);
    try {
      const { nextPath } = await saveComicRecordById(record.id);
      finishActivity(activityId, "success", `Saved changes for ${filename}`);
      setSaveFlash(true);
      window.setTimeout(() => setSaveFlash(false), 1100);
      return nextPath;
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : "Unable to save metadata.";
      finishActivity(activityId, "error", `Unable to save ${filename}`, message);
      setError(message);
      return null;
    } finally {
      setSavingAllPending(false);
    }
  }

  const clearIdentifiedMatchForPath = useCallback((path: string) => {
    setIdentifiedMatches((current) => {
      if (!current[path]) return current;
      const next = { ...current };
      delete next[path];
      return next;
    });
  }, []);
  const updateIdentifiedMatchSelectionForPath = useCallback((path: string, selectedFields: string[]) => {
    setIdentifiedMatches((current) => {
      const match = current[path];
      if (!match) return current;
      return { ...current, [path]: { ...match, selectedFields } };
    });
  }, []);

  useEffect(() => {
    if (identifySession.open && identifySession.comicPath && activeResultPath !== identifySession.comicPath) resetIdentifySession();
  }, [activeResultPath, identifySession.open, identifySession.comicPath]);

  useEffect(() => {
    fetch("/api/status").then((response) => {
      if (!response.ok) throw new Error("API returned " + response.status);
      return response.json() as Promise<ApiStatus>;
    }).then(setApiStatus).catch((reason: Error) => setApiError(reason.message));
  }, []);

  useEffect(() => {
    if (apiStatus?.product_name) document.title = apiStatus.product_name;
  }, [apiStatus?.product_name]);

  useEffect(() => {
    if (!coverLightboxOpen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") setCoverLightboxOpen(false);
    }
    window.addEventListener("keydown", closeOnEscape);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", closeOnEscape);
    };
  }, [coverLightboxOpen]);

  const closeSettings = useCallback(() => {
    setSettingsOpen(false);
    if (window.history.state?.applicationSettings) {
      const nextState = { ...window.history.state };
      delete nextState.applicationSettings;
      window.history.replaceState(nextState, "", window.location.href);
    }
  }, []);

  useEffect(() => {
    if (!settingsOpen) return;
    window.history.pushState({ ...(window.history.state ?? {}), applicationSettings: true }, "", window.location.href);
    const handleBack = () => setSettingsOpen(false);
    window.addEventListener("popstate", handleBack);
    return () => window.removeEventListener("popstate", handleBack);
  }, [settingsOpen]);

  useEffect(() => {
    if (!pickerMode && !settingsOpen && !renameOpen) return;
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      if (renameFormatEditorOpen) {
        setRenameFormatEditorOpen(false);
        return;
      }
      if (pickerMode) setPickerMode(null);
      if (settingsOpen) closeSettings();
      if (renameOpen) setRenameOpen(false);
    }
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [pickerMode, settingsOpen, renameOpen, renameFormatEditorOpen]);

  function setIdentifyActivityAction(message: string) {
    const activityId = identifyActivityIdRef.current;
    if (activityId) updateActivity(activityId, { message, detail: identifyLogRef.current.join("\n") });
  }

  function finishIdentifyActivity(status: "success" | "error" | "cancelled", message: string) {
    const activityId = identifyActivityIdRef.current;
    if (!activityId) return;
    finishActivity(activityId, status, message, identifyLogRef.current.join("\n"));
    identifyActivityIdRef.current = null;
  }

  function addIdentifyLog(message: string) {
    const line = new Date().toLocaleTimeString() + "  " + message;
    identifyLogRef.current = [...identifyLogRef.current, line];
    const activityId = identifyActivityIdRef.current;
    if (activityId) updateActivity(activityId, { detail: identifyLogRef.current.join("\n") });
  }

  function isCurrentIdentifyRequest(sessionId: number, controller: AbortController) {
    return identifySessionIdRef.current === sessionId && !controller.signal.aborted;
  }

  function resetIdentifySession() {
    finishIdentifyActivity("cancelled", "Identification closed");
    identifyAbortRef.current?.abort();
    identifySessionIdRef.current += 1;
    identifyAbortRef.current = null;
    setIdentifySession(createIdentifySession(identifySessionIdRef.current));
  }

  async function tryAutoSelectSeries(candidates: any[], payload: any, requestedIssueNumber = issueSearchNumber, sessionId = identifySessionIdRef.current, controller = identifyAbortRef.current) {
    if (!candidates.length) return false;
    if (payload.deep_search_triggered) {
      addIdentifyLog("Saved cover failed verification. Running expanded searches using filename evidence and existing metadata.");
      if (Array.isArray(payload.deep_search_queries)) {
        payload.deep_search_queries.forEach((query: string) => addIdentifyLog("Deep-search query: " + query));
      }
    }
    const savedIssue = payload.saved_issue_resolution?.issue;
    const savedIssueVolumeId = Number(payload.saved_issue_resolution?.volume?.id ?? savedIssue?.volume?.id);
    const selection = payload.automatic_selection ?? { candidate: null, reason: "series candidates remain ambiguous" };
    let chosen: any = selection.candidate;
    const reason = selection.reason;
    // If title/publisher/year evidence cannot distinguish several series runs,
    // use the issue number, publication year, and actual cover to identify the
    // correct run. This is especially important for filename-only comics.
    const identifyMetadata = getIdentifyMetadata();
    const issueYear = identifyMetadata.year ?? null;
    if (!chosen && requestedIssueNumber.trim() && issueYear && controller
        && isCurrentIdentifyRequest(sessionId, controller)) {
      // The initial search response already contains the backend-qualified,
      // bounded shortlist. Pass only those records to the shared orchestrator.
      const crossVolumeIds = new Set<number>(
        (payload.cross_volume_candidate_ids ?? []).map(Number),
      );
      const qualifiedCandidates = candidates.filter((candidate) =>
        crossVolumeIds.has(Number(candidate.volume?.id))
      );
      addIdentifyLog("Series ranking is ambiguous. Checking the requested issue and cover across "
        + qualifiedCandidates.length + " likely series runs.");
      let identified: any = null;
      if (qualifiedCandidates.length) {
        try {
          const crossPayload = await identifyCrossVolume({
            candidates: qualifiedCandidates,
            issue_number: requestedIssueNumber.trim(),
            year: issueYear,
            collected_issue_range: collectedRangeHint ? identifyMetadata.issue_number ?? null : null,
            comic_path: activeResult?.path ?? null,
          }, controller.signal);
          identified = crossPayload.cross_volume_selection ?? null;
        } catch (reason) {
          if (reason instanceof DOMException && reason.name === "AbortError") return false;
          addIdentifyLog("Cross-series issue search failed: " + (reason instanceof Error ? reason.message : "Unknown error."));
        }
      }
      if (!isCurrentIdentifyRequest(sessionId, controller)) return false;
      if (identified) {
        setSelectedVolume(identified.volume);
        setIssueCandidates(identified.candidates);
        setSelectedIssue(identified.issue);
        setIdentifyStage("review");
        addIdentifyLog("Identified " + identified.volume.name + " #" + identified.issue.issue_number
          + (identified.coverMatch ? " using an exact cover match." : " using a unique issue-number and year match. Review the covers before accepting."));
        return true;
      }
      addIdentifyLog("Found issue-number candidates, but the series or cover match remains ambiguous. Choose the correct series manually.");
    }
    if (!chosen) {
      if (requestedIssueNumber.trim() && !issueYear) {
        addIdentifyLog("A publication year is needed for an efficient cross-series issue search. Choose a series manually to continue.");
      }
      addIdentifyLog("Series candidates need manual selection because the best match is ambiguous or lacks enough evidence.");
      return false;
    }
    addIdentifyLog("Auto-selected series " + chosen.volume.name + " using " + reason + ".");
    const preferredSavedIssueId = payload.saved_id_verification?.verified
      && payload.saved_issue_resolution?.issue?.id
      && savedIssueVolumeId === Number(chosen.volume.id)
      ? Number(payload.saved_issue_resolution.issue.id)
      : null;
    if (!controller || !isCurrentIdentifyRequest(sessionId, controller)) return false;
    await loadIssuesForVolume(chosen.volume, requestedIssueNumber, preferredSavedIssueId, sessionId, controller);
    return isCurrentIdentifyRequest(sessionId, controller);
  }

  async function startIdentify() {
    const inspection = activeResult?.inspection;
    const targetComicPath = activeResult?.path;
    if (!inspection || !activeResult?.ok || !targetComicPath) return;
    clearIdentifiedMatchForPath(targetComicPath);
    const metadata = getIdentifyMetadata(activeResult);
    const filename = activeResult.path.split("/").pop() ?? "";
    const baseName = filename.replace(/\.(cbz|cbr)$/i, "");
    const inferredSeries = String(metadata.official_series ?? "").trim() || String(metadata.series ?? "").trim() || baseName;
    const title = String(metadata.title ?? "").trim();
    const originalQuery = title && !inferredSeries.toLowerCase().includes(title.toLowerCase())
      ? inferredSeries + " " + title
      : inferredSeries;
    const query = comicVineSearchIncludeTitle ? originalQuery : inferredSeries;
    const providerQueryBase = query.split(/\s+/).filter(Boolean).join(" ");
    const searchYear = metadata.title ? String(metadata.year ?? "").trim() : "";
    const providerQuery = /^(?:19|20)\d{2}$/.test(searchYear) && !providerQueryBase.includes(searchYear)
      ? providerQueryBase + " " + searchYear
      : providerQueryBase;
    finishIdentifyActivity("cancelled", "Identification restarted");
    identifyAbortRef.current?.abort();
    identifyLogRef.current = [];
    const sessionId = ++identifySessionIdRef.current;
    const controller = new AbortController();
    identifyAbortRef.current = controller;
    const rawIssueNumber = String(metadata.issue_number ?? "").trim();
    const collectedRange = /^\d+(?:\.\d+)?\s*-\s*\d+(?:\.\d+)?$/.test(rawIssueNumber);
    const issueNumber = collectedRange ? "" : rawIssueNumber;
    setIdentifySession({
      ...createIdentifySession(sessionId, activeResult.path), open: true, busy: true,
      seriesSearchQuery: query, issueSearchNumber: issueNumber, collectedRangeHint: collectedRange,
    });
    identifyActivityIdRef.current = startActivity("Identify", "Finding series");
    addIdentifyLog("Using metadata extracted when the file was opened.");
    addIdentifyLog("Checking saved ComicVine identifiers in Notes.");
    if (collectedRange) addIdentifyLog("ComicInfo Number is a contained-issue range. It will not be compared with ComicVine publication issue numbers.");
    addIdentifyLog("Checking saved ComicVine IDs before searching by series/title: " + query);
    try {
      const payload = await searchComicVineSeries({
        query,
        provider_query: providerQuery,
        publisher: metadata.publisher ?? null,
        year: metadata.year ?? null,
        series_year: getIdentifySeriesYear(activeResult) ?? metadata.series_year ?? null,
        title: metadata.title ?? null,
        writer: metadata.writer ?? null,
        format: metadata.format ?? null,
        notes: metadata.notes ?? null,
        comic_path: activeResult.path,
        issue_number: issueNumber || null,
        force_search: false,
        use_filename_parser: false,
        max_pages: 5,
      }, controller.signal);
      if (!isCurrentIdentifyRequest(sessionId, controller)) return;
      const candidates = Array.isArray(payload.candidates) ? payload.candidates : [];
      const previousTag = payload.previously_tagged_candidate ?? null;
      const previousVolumeId = Number(previousTag?.volume?.id);
      const manualCandidates = Number.isFinite(previousVolumeId)
        ? candidates.filter((candidate: any) => Number(candidate.volume?.id) !== previousVolumeId)
        : candidates;
      setPreviouslyTaggedCandidate(previousTag);
      setSeriesSearchQuery(payload.query ?? query);
      if (payload.publisher_context?.source === "confirmed_history" && payload.publisher_context.publisher) {
        addIdentifyLog("No publisher was supplied by the comic. Preferring "
          + payload.publisher_context.publisher + " based on "
          + payload.publisher_context.confirmed_volume_count
          + " confirmed series record(s). Other publisher results remain available.");
      }
      setSavedIssueId(payload.saved_id_verification?.verified && payload.saved_issue_resolution?.issue?.id ? Number(payload.saved_issue_resolution.issue.id) : null);
      setSeriesCandidates(manualCandidates);
      addIdentifyLog(payload.search_skipped_for_verified_saved_id
        ? "Saved ComicVine ID passed identity verification, skipped broad series search."
        : "Saved ComicVine ID was not trusted. Ran a fresh broad series search and ignored the saved ID.");
      if (payload.saved_id_verification?.reason) addIdentifyLog("Saved-ID verification: " + payload.saved_id_verification.reason);
      if (payload.saved_cover_verification?.reason) addIdentifyLog("Saved-cover verification: " + payload.saved_cover_verification.reason);
      if (payload.search_skipped_for_verified_saved_id) addIdentifyLog("A saved ComicVine volume ID was verified and included.");
      if (previousTag) addIdentifyLog("The previously tagged series is shown first for manual comparison because its saved ID did not pass verification.");
      if (payload.warnings?.length) payload.warnings.forEach((warning: string) => addIdentifyLog("Warning: " + warning));
      if (!manualCandidates.length && !previousTag) {
        addIdentifyLog("No series candidates were found. Try correcting the series name in ComicInfo.xml.");
        setIdentifyActivityAction("No series found");
      } else if (!(await tryAutoSelectSeries(manualCandidates, payload, issueNumber, sessionId, controller)) && isCurrentIdentifyRequest(sessionId, controller)) {
        addIdentifyLog("Select the correct series to search its issue records.");
        setIdentifyActivityAction(manualCandidates.length ? "Choose series" : "No series found");
      }
    } catch (reason) {
      if (!isCurrentIdentifyRequest(sessionId, controller)) return;
      if (reason instanceof DOMException && reason.name === "AbortError") return;
      else {
        const message = reason instanceof Error ? reason.message : "Unable to identify this comic.";
        setIdentifyError(message);
        addIdentifyLog("Search failed: " + message);
        setIdentifyActivityAction("Search failed");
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
    setIdentifyActivityAction("Finding series");
    addIdentifyLog("Searching ComicVine series again using: " + query);
    try {
      const metadata = getIdentifyMetadata(activeResult);
      const payload = await searchComicVineSeries({
        query,
        publisher: metadata.publisher ?? null,
        year: metadata.year ?? null,
        series_year: getIdentifySeriesYear(activeResult) ?? metadata.series_year ?? null,
        title: metadata.title ?? null,
        writer: metadata.writer ?? null,
        format: metadata.format ?? null,
        notes: metadata.notes ?? null,
        comic_path: activeResult.path,
        issue_number: issueSearchNumber.trim() || null,
        force_search: true,
        max_pages: 5,
      }, controller.signal);
      if (!isCurrentIdentifyRequest(sessionId, controller)) return;
      const candidates = Array.isArray(payload.candidates) ? payload.candidates : [];
      const previousTag = payload.previously_tagged_candidate ?? null;
      const previousVolumeId = Number(previousTag?.volume?.id);
      const manualCandidates = Number.isFinite(previousVolumeId)
        ? candidates.filter((candidate: any) => Number(candidate.volume?.id) !== previousVolumeId)
        : candidates;
      setPreviouslyTaggedCandidate(previousTag);
      setSavedIssueId(payload.saved_id_verification?.verified && payload.saved_issue_resolution?.issue?.id ? Number(payload.saved_issue_resolution.issue.id) : null);
      setSeriesCandidates(manualCandidates);
      addIdentifyLog("Re-search returned " + manualCandidates.length + " ranked series candidate(s).");
      if (payload.warnings?.length) payload.warnings.forEach((warning: string) => addIdentifyLog("Warning: " + warning));
      if (manualCandidates.length) {
        const selectedAutomatically = await tryAutoSelectSeries(manualCandidates, payload, issueSearchNumber, sessionId, controller);
        if (!selectedAutomatically && isCurrentIdentifyRequest(sessionId, controller)) setIdentifyActivityAction("Choose series");
      } else setIdentifyActivityAction("No series found");
    } catch (reason) {
      if (!isCurrentIdentifyRequest(sessionId, controller)) return;
      if (reason instanceof DOMException && reason.name === "AbortError") return;
      const message = reason instanceof Error ? reason.message : "Unable to search this series.";
      setIdentifyError(message);
      addIdentifyLog("Re-search failed: " + message);
      setIdentifyActivityAction("Search failed");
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
    setIdentifyActivityAction("Finding issues");
    const controller = requestController ?? new AbortController();
    if (!requestController) {
      identifyAbortRef.current?.abort();
      identifyAbortRef.current = controller;
    }
    addIdentifyLog("Loading issue records for " + (volume.name ?? "selected series") + ".");
    try {
      const payload = await loadComicVineIssues({
        volume_id: Number(volume.id),
        issue_number: requestedNumber.trim() || null,
        collected_issue_range: collectedRangeHint ? getIdentifyMetadata().issue_number ?? null : null,
        preferred_saved_issue_id: preferredSavedIssueId,
        comic_path: activeResult?.path ?? null,
        limit: 100,
        max_pages: 100,
      }, controller.signal);
      if (!isCurrentIdentifyRequest(sessionId, controller)) return;
      const candidates = Array.isArray(payload.candidates) ? payload.candidates : [];
      setIssueCandidates(candidates);
      addIdentifyLog("Loaded " + candidates.length + " verified issue(s) from the selected series across " + payload.pages_fetched + " page(s)" + (payload.total_results != null ? " (" + payload.total_results + " reported by ComicVine)" : "") + ".");
      if (payload.pagination_complete === false) addIdentifyLog("The provider result limit was reached before the full series list was retrieved. The displayed list may be incomplete.");
      addIdentifyLog(payload.exact_match_count
        ? "Found " + payload.exact_match_count + " exact issue-number match(es) within this series."
        : requestedNumber.trim()
          ? "No exact issue-number match exists in the loaded pages of this series. Other series will not be substituted."
          : "Showing the selected series' issue list.");
      if (payload.excluded_wrong_volume) addIdentifyLog("Excluded " + payload.excluded_wrong_volume + " issue record(s) belonging to a different ComicVine volume.");
      if (payload.excluded_missing_volume) addIdentifyLog("Excluded " + payload.excluded_missing_volume + " issue record(s) with no verifiable parent volume.");
      if (!candidates.length) addIdentifyLog("No verified issue records were returned for this selected series.");
      else if (payload.automatic_selection) {
        setSelectedIssue(payload.automatic_selection.issue);
        setIdentifyStage("review");
        addIdentifyLog("Auto-selected the issue using " + (payload.automatic_selection_reason || "the shared backend evidence rules") + ". Review the covers before accepting it.");
      } else if (requestedNumber.trim() || preferredSavedIssueId || collectedRangeHint) {
        addIdentifyLog("Issue candidates need manual selection because no single candidate has sufficiently strong saved-ID, collection-content, cover, or publication-number evidence.");
      } else {
        addIdentifyLog("No issue number was supplied. Choose a publication manually, especially for collected editions.");
      }
      setIdentifyActivityAction(payload.automatic_selection ? "Reviewing match" : candidates.length ? "Choose issue" : "No issues found");
    } catch (reason) {
      if (!isCurrentIdentifyRequest(sessionId, controller)) return;
      if (reason instanceof DOMException && reason.name === "AbortError") return;
      const message = reason instanceof Error ? reason.message : "Unable to load issue records.";
      setIdentifyError(message);
      addIdentifyLog("Issue lookup failed: " + message);
      setIdentifyActivityAction("Issue search failed");
    } finally {
      if (isCurrentIdentifyRequest(sessionId, controller)) setIdentifyBusy(false);
    }
  }

  function cancelIdentification() {
    if (activeResult?.path) clearIdentifiedMatchForPath(activeResult.path);
    resetIdentifySession();
  }

  async function applyIdentifiedMatch() {
    if (!selectedVolume || !selectedIssue) return;
    const targetComicPath = activeResult?.path;
    if (!targetComicPath) return;
    const volume = selectedVolume;
    const issue = selectedIssue;
    setIdentifyBusy(true);
    setIdentifyActivityAction("Preparing metadata");
    addIdentifyLog("Building the shared ComicVine metadata proposal and retrieving creator credits.");
    try {
      const payload = await fetchComicVineIssueMetadata({
        issue_id: Number(issue.id),
        existing_metadata: getIdentifyMetadata(activeResult),
        selected_volume: volume,
        selected_issue: issue,
      });
      const enrichmentError = payload.enrichment_error as string | undefined;
      if (enrichmentError) addIdentifyLog("Creator enrichment was unavailable. The shared metadata proposal uses the verified selected issue details.");
      setIdentifiedMatches((current) => ({
        ...current,
        [targetComicPath]: {
          volume,
          issue,
          metadata: payload.metadata ?? {},
          selectedFields: Object.entries(payload.metadata ?? {}).filter(([, value]) => String(value).trim()).map(([field]) => field),
          enrichmentError,
        },
      }));
      finishIdentifyActivity("success", "Metadata ready");
      resetIdentifySession();
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : "Unable to build the metadata proposal.";
      setIdentifyError(message);
      addIdentifyLog("Metadata proposal failed: " + message);
      setIdentifyActivityAction("Metadata failed");
    } finally {
      setIdentifyBusy(false);
    }
  }

  async function browseTo(nextPath: string, offset = 0, refresh = false) {
    setPickerLoading(true);
    setPickerError(null);
    try {
      // Keep the current snapshot for pagination, but create a new snapshot
      // whenever the user explicitly opens or refreshes a directory.
      const sessionId = !refresh && pickerBrowse?.path === nextPath ? pickerBrowse.session_id : null;
      const query = new URLSearchParams({ path: nextPath, offset: String(offset), limit: "200" });
      if (sessionId) query.set("session_id", sessionId);
      // Encode spaces as %20 rather than URLSearchParams' "+" form. Both are
      // valid query encodings, but %20 is handled consistently by HTTP proxies.
      const requestUrl = () => "/api/files?" + query.toString().replace(/\+/g, "%20");
      let response = await fetch(requestUrl());
      if (response.status === 410 && sessionId) {
        query.delete("session_id");
        query.set("offset", "0");
        response = await fetch(requestUrl());
        offset = 0;
      }
      const payload = await response.json().catch(() => null);
      if (!payload || typeof payload !== "object") {
        throw new Error(`Directory browser returned an unexpected response (HTTP ${response.status}).`);
      }
      if (!response.ok) throw new Error(payload.detail ?? "Unable to browse mapped comics.");
      setPickerBrowse(payload as BrowseResult);
      setPickerPath(nextPath);
      setPickerOffset(offset);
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
    void browseTo(".", 0, true);
  }

  const pickerFiles = useMemo(() => pickerBrowse?.entries.filter((entry) => entry.kind === "file") ?? [], [pickerBrowse]);

  function togglePickerFile(filePath: string) {
    if (pickerSelection.includes(filePath)) {
      setPickerSelection((current) => current.filter((item) => item !== filePath));
      return;
    }
    if (pickerSelection.length >= maxBulkComicItems) {
      setPickerError(`Select up to ${maxBulkComicItems} comics at a time.`);
      return;
    }
    setPickerSelection((current) => [...current, filePath]);
  }

  async function requestInspection(paths: string[]): Promise<InspectionResult[]> {
    const inspected: InspectionResult[] = [];
    for (let offset = 0; offset < paths.length; offset += 100) {
      const response = await fetch("/api/comics/inspect-mapped", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ paths: paths.slice(offset, offset + 100) }),
      });
      const contentType = response.headers.get("content-type") ?? "unknown content type";
      const responseText = await response.text();
      let payload: any = null;
      try {
        payload = responseText ? JSON.parse(responseText) : null;
      } catch {
        const preview = responseText.replace(/\s+/g, " ").slice(0, 160);
        throw new Error(
          `Inspection request returned a non-JSON response (HTTP ${response.status}, ${contentType})`
          + (preview ? `: ${preview}` : "."),
        );
      }
      if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
        throw new Error(`Inspection request returned an invalid JSON response (HTTP ${response.status}).`);
      }
      if (!response.ok) throw new Error(payload.detail ?? `Inspection request failed (HTTP ${response.status}).`);
      if (!Array.isArray(payload.results)) {
        throw new Error("Inspection request returned JSON without a results list.");
      }
      const batch = payload.results as InspectionResponse[];
      await storePageNames(batch.filter((item) => item.ok && item.inspection).map((item) => ({
        path: item.path,
        pages: item.inspection?.pages ?? [],
      })));
      inspected.push(...batch.map((item) => {
        if (!item.inspection) return { path: item.path, ok: item.ok, error: item.error };
        const record = createComicRecord(item.path, item.inspection);
        return { path: item.path, ok: item.ok, inspection: record.inspection, record };
      }));
    }
    return inspected;
  }

  async function updateStoredInspection(path: string, nextPath: string, inspection: Inspection) {
    setResults((current) => current.map((item) => {
      if (item.path !== path) return item;
      const record = item.record ? rebaseComicRecord(item.record, nextPath, inspection) : createComicRecord(nextPath, inspection);
      return { ...item, path: nextPath, inspection: record.inspection, record };
    }));
    if (activeResultPath === path) setActivePageNames(inspection.pages ?? []);
    try {
      if (path !== nextPath) await movePageNames(path, nextPath);
      await storePageNames([{ path: nextPath, pages: inspection.pages ?? [] }]);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to update stored comic page names.");
    }
  }

  async function handleMovedComics(
    moved: Array<{ old_path: string; path: string }>,
    unchanged: string[],
  ) {
    const movedPaths = new Map(moved.map((item) => [item.old_path, item.path]));
    setIdentifiedMatches((current) => {
      const paths = [...movedPaths.keys()].filter((path) => current[path]);
      if (!paths.length) return current;
      const next = { ...current };
      for (const path of paths) delete next[path];
      return next;
    });
    // Moved comics are removed from the current inspection results. Their page
    // names are rebuilt by the next inspection at the destination path, so an
    // IndexedDB cache migration is unnecessary and must not delay unlocking the
    // workspace after the archive transaction has completed.
    const remaining = results.filter((item) => !movedPaths.has(item.path));
    setResults(remaining);
    const activeStillAvailable = remaining.some((item) =>
      item.path === activeResultPath && item.ok && item.inspection
    );
    if (!activeStillAvailable) {
      const fallbackIndex = remaining.findIndex((item) => item.ok && item.inspection);
      const nextIndex = fallbackIndex >= 0 ? fallbackIndex : (remaining.length ? 0 : -1);
      setActiveResultPath(nextIndex >= 0 ? remaining[nextIndex].path : null);
      setSelectedResultsPage(nextIndex >= 0 ? Math.floor(nextIndex / selectedResultsPageSize) : 0);
    }
    setBulkSelection(new Set(unchanged));
  }

  async function inspectPaths(paths: string[], confirmed = false) {
    if (!paths.length) return;
    if (paths.length > maxBulkComicItems) {
      setError(`Select no more than ${maxBulkComicItems} comics at a time.`);
      return;
    }
    if (pendingMetadataCount && !confirmed) {
      // Close the picker before showing the unsaved-changes confirmation.
      // Keeping both overlays mounted can put confirmation buttons above
      // picker controls on mobile.
      setPickerMode(null);
      setPendingOpenRequest({ kind: "files", paths });
      return;
    }
    setInspecting(true);
    setError(null);
    setPickerError(null);
    setResults([]);
    setSelectedResultsPage(0);
    setBulkSelection(new Set());
    setAutoRunStatuses({});
    setActiveResultPath(null);
    setActivePageNames([]);
    setIdentifiedMatches({});
    resetIdentifySession();
    try {
      await clearPageNames();
      const inspected = await requestInspection(paths);
      setResults(inspected);
      recordAutomaticMigrationActivity(inspected);
      promptForDetectedRepairs(inspected);
      setActiveResultPath(inspected.find((item) => item.ok)?.path ?? inspected[0]?.path ?? null);
      setPickerMode(null);
    } catch (reason) {
      try { await clearPageNames(); } catch { /* Preserve the original inspection error. */ }
      setError(reason instanceof Error ? reason.message : "Unable to inspect selected comics.");
    } finally {
      setInspecting(false);
    }
  }

  async function inspectDirectory(confirmed = false) {
    if (pendingMetadataCount && !confirmed) {
      setPickerMode(null);
      setPendingOpenRequest({ kind: "directory" });
      return;
    }
    setInspecting(true);
    setError(null);
    setResults([]);
    setSelectedResultsPage(0);
    setBulkSelection(new Set());
    setAutoRunStatuses({});
    setActiveResultPath(null);
    setActivePageNames([]);
    setIdentifiedMatches({});
    resetIdentifySession();
    try {
      await clearPageNames();
      let inspected: InspectionResult[] = [];
      let completed = false;
      for (let attempt = 0; attempt < 2 && !completed; attempt += 1) {
        inspected = [];
        let offset = 0;
        let total = 0;
        let hasMore = true;
        let discoverySessionId: string | null = null;
        try {
          while (hasMore && offset < maxBulkComicItems) {
            const query = new URLSearchParams({
              path: pickerPath,
              recursive: String(recursiveFolderInspection),
              offset: String(offset),
              limit: "500",
              ...(discoverySessionId ? { session_id: discoverySessionId } : {}),
            });
            const response = await fetch("/api/comics/discover-folder?" + query.toString().replace(/\+/g, "%20"));
            const payload = await response.json().catch(() => null);
            if (!payload || typeof payload !== "object") {
              throw new Error(`Folder discovery returned an unexpected response (HTTP ${response.status}).`);
            }
            if (response.status === 410 && attempt === 0) {
              throw new Error("DISCOVERY_SESSION_EXPIRED");
            }
            if (!response.ok) throw new Error(payload.detail ?? "Folder discovery failed.");
            total = Number(payload.total ?? 0);
            discoverySessionId = String(payload.session_id ?? discoverySessionId ?? "");
            const pagePaths = payload.paths as string[];
            if (pagePaths.length) inspected.push(...await requestInspection(pagePaths));
            hasMore = Boolean(payload.has_more) && offset + pagePaths.length < maxBulkComicItems;
            offset += pagePaths.length;
            if (hasMore && !pagePaths.length) throw new Error("Folder discovery did not advance. Please refresh and try again.");
          }
          if (!total) {
            setResults([]);
            setPickerMode(null);
            return;
          }
          completed = true;
          if (total > maxBulkComicItems) {
            setError(`This folder contains more than ${maxBulkComicItems} comics. The first ${maxBulkComicItems} were inspected. Open a smaller folder to inspect the rest.`);
          }
        } catch (reason) {
          if (reason instanceof Error && reason.message === "DISCOVERY_SESSION_EXPIRED" && attempt === 0) {
            await clearPageNames();
            continue;
          }
          throw reason;
        }
      }
      if (!completed) throw new Error("Folder discovery expired more than once. Please try again.");
      setResults(inspected);
      recordAutomaticMigrationActivity(inspected);
      promptForDetectedRepairs(inspected);
      setActiveResultPath(inspected.find((item) => item.ok)?.path ?? inspected[0]?.path ?? null);
      setPickerMode(null);
    } catch (reason) {
      try { await clearPageNames(); } catch { /* Preserve the original discovery error. */ }
      setPickerError(reason instanceof Error ? reason.message : "Unable to discover this folder.");
    } finally {
      setInspecting(false);
    }
  }

  useEffect(() => {
    let active = true;
    async function loadRenameSettings() {
      try {
        const response = await fetch("/api/settings");
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.detail ?? "Unable to load saved settings.");
        let settings = payload.settings;
        const storedKeys = new Set<string>(payload.stored_keys ?? []);
        let legacyLayout: string | null = null;
        try {
          legacyLayout = localStorage.getItem("comicforge.identify.resultLayout");
        } catch { /* Server settings remain available when browser storage is disabled. */ }
        const preferenceMigration: Record<string, unknown> = {};
        if (!storedKeys.has("identify_result_layout") && legacyLayout !== null) {
          settings = { ...settings, identify_result_layout: legacyLayout === "list" ? "list" : "grid" };
          preferenceMigration.identify_result_layout = settings.identify_result_layout;
        }
        if (!payload.configured) {
          const legacyFormat = localStorage.getItem("comicsmith.renameFormat");
          const legacyIssuePadding = localStorage.getItem("comicsmith.issuePadding");
          const legacyVolumePadding = localStorage.getItem("comicsmith.volumePadding");
          if (legacyFormat !== null || legacyIssuePadding !== null || legacyVolumePadding !== null) {
            settings = {
              ...settings,
              rename_format: legacyFormat ?? settings.rename_format,
              issue_padding: Number(legacyIssuePadding ?? settings.issue_padding),
              volume_padding: Number(legacyVolumePadding ?? settings.volume_padding),
            };
            const migration = await fetch("/api/settings", {
              method: "PUT",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify(settings),
            });
            if (!migration.ok) throw new Error("Unable to migrate existing filename preferences.");
          }
        }
        if (Object.keys(preferenceMigration).length) {
          const migration = await fetch("/api/settings", {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(preferenceMigration),
          });
          if (!migration.ok) throw new Error("Unable to migrate existing Identify preferences.");
          try {
            localStorage.removeItem("comicforge.identify.resultLayout");
          } catch { /* The server copy is authoritative once migration succeeds. */ }
        }
        if (!active) return;
        setRenameFormat(settings.rename_format);
        setIssuePadding(String(settings.issue_padding));
        setVolumePadding(String(settings.volume_padding));
        setRenameJobFormat(settings.rename_format);
        setRenameJobIssuePadding(String(settings.issue_padding));
        setRenameJobVolumePadding(String(settings.volume_padding));
        setIdentifyField("resultLayout", settings.identify_result_layout === "list" ? "list" : "grid");
        setAutoRepair(settings.auto_repair === true);
        setComicVineSearchIncludeTitle(settings.comicvine_search_include_title !== false);
        setComicVineMatchToOfficialSeries(settings.comicvine_match_to_official_series === true);
        setRenameSettingsLoaded(true);
        setRenameSettingsStatus("saved");
      } catch (reason) {
        if (!active) return;
        setRenameError(reason instanceof Error ? reason.message : "Unable to load saved settings.");
        setRenameSettingsStatus("error");
      }
    }
    void loadRenameSettings();
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!renameSettingsLoaded) return;
    if (!renameSettingsAutosaveInitializedRef.current) {
      renameSettingsAutosaveInitializedRef.current = true;
      return;
    }
    setRenameSettingsStatus("saving");
    const timeout = window.setTimeout(async () => {
      try {
        const response = await fetch("/api/settings", {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            rename_format: renameFormat,
            issue_padding: Number(issuePadding),
            volume_padding: Number(volumePadding),
            identify_result_layout: resultLayout,
          }),
        });
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.detail ?? "Unable to save settings.");
        setRenameSettingsStatus("saved");
      } catch (reason) {
        setRenameSettingsStatus("error");
        setRenameError(reason instanceof Error ? reason.message : "Unable to save settings.");
      }
    }, 500);
    return () => window.clearTimeout(timeout);
  }, [renameFormat, issuePadding, volumePadding, resultLayout, renameSettingsLoaded]);

  const renameJobInitializedRef = useRef(false);
  useEffect(() => {
    if (!renameOpen) {
      renameJobInitializedRef.current = false;
      return;
    }
    if (!renameSettingsLoaded || renameJobInitializedRef.current) return;
    renameJobInitializedRef.current = true;
    setRenameJobFormat(renameFormat);
    setRenameJobIssuePadding(issuePadding);
    setRenameJobVolumePadding(volumePadding);
    setRenamePreview([]);
    setRenameFilenameOverrides({});
  }, [renameOpen, renameSettingsLoaded, renameFormat, issuePadding, volumePadding]);

  const [renameJobExample, setRenameJobExample] = useState("Generating example...");
  useEffect(() => {
    if (!renameOpen) return;
    const controller = new AbortController();
    const timeout = window.setTimeout(async () => {
      try {
        const response = await fetch("/api/comics/rename-example", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ format: renameJobFormat, issue_padding: Number(renameJobIssuePadding), volume_padding: Number(renameJobVolumePadding) }),
          signal: controller.signal,
        });
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.detail ?? "Unable to generate filename example.");
        setRenameJobExample(String(payload.example ?? "No filename generated"));
      } catch (reason) {
        if (controller.signal.aborted) return;
        setRenameJobExample(reason instanceof Error ? reason.message : "Unable to generate filename example.");
      }
    }, 200);
    return () => { window.clearTimeout(timeout); controller.abort(); };
  }, [renameOpen, renameJobFormat, renameJobIssuePadding, renameJobVolumePadding]);

  useEffect(() => {
    if (!renameSettingsLoaded) return;
    const controller = new AbortController();
    const timeout = window.setTimeout(async () => {
      try {
        const response = await fetch("/api/comics/rename-example", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            format: renameFormat,
            issue_padding: Number(issuePadding),
            volume_padding: Number(volumePadding),
          }),
          signal: controller.signal,
        });
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.detail ?? "Unable to generate filename example.");
        setRenameExample(String(payload.example ?? "No filename generated"));
      } catch (reason) {
        if (controller.signal.aborted) return;
        setRenameExample(reason instanceof Error ? reason.message : "Unable to generate filename example.");
      }
    }, 200);
    return () => {
      window.clearTimeout(timeout);
      controller.abort();
    };
  }, [renameFormat, issuePadding, volumePadding, renameSettingsLoaded]);

  async function saveAutoRepairSetting(enabled: boolean) {
    setAutoRepairSaving(true);
    setAutoRepairError(null);
    try {
      const response = await fetch("/api/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ auto_repair: enabled }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Unable to save Auto Migration setting.");
      setAutoRepair(payload.settings.auto_repair === true);
    } catch (reason) {
      setAutoRepairError(reason instanceof Error ? reason.message : "Unable to save Auto Migration setting.");
      throw reason;
    } finally {
      setAutoRepairSaving(false);
    }
  }

  async function saveComicVineMatchDestination(enabled: boolean) {
    const previousValue = comicVineMatchToOfficialSeries;
    setComicVineMatchToOfficialSeries(enabled);
    setComicVineMatchDestinationSaving(true);
    setComicVineMatchDestinationError(null);
    try {
      const response = await fetch("/api/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ comicvine_match_to_official_series: enabled }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Unable to save ComicVine match preference.");
      setComicVineMatchToOfficialSeries(payload.settings.comicvine_match_to_official_series === true);
    } catch (reason) {
      setComicVineMatchToOfficialSeries(previousValue);
      setComicVineMatchDestinationError(reason instanceof Error ? reason.message : "Unable to save ComicVine match preference.");
    } finally {
      setComicVineMatchDestinationSaving(false);
    }
  }

  async function saveComicVineSearchPreference(enabled: boolean) {
    const previousValue = comicVineSearchIncludeTitle;
    setComicVineSearchIncludeTitle(enabled);
    setComicVineSearchTitleSaving(true);
    setComicVineSearchPreferenceError(null);
    try {
      const response = await fetch("/api/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ comicvine_search_include_title: enabled }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Unable to save ComicVine search preference.");
      setComicVineSearchIncludeTitle(payload.settings.comicvine_search_include_title !== false);
    } catch (reason) {
      setComicVineSearchIncludeTitle(previousValue);
      setComicVineSearchPreferenceError(reason instanceof Error ? reason.message : "Unable to save ComicVine search preference.");
    } finally {
      setComicVineSearchTitleSaving(false);
    }
  }

  function recordAutomaticMigrationActivity(items: InspectionResult[]) {
    const summary = summarizeAutomaticMigrations(items);
    if (!summary) return;
    const activityId = startActivity("Auto Migration", `Migrating metadata in ${summary.count} comic(s)`);
    finishActivity(activityId, "success", summary.message, summary.detail);
  }

  function promptForDetectedRepairs(items: InspectionResult[]) {
    const pending = items.flatMap((item) => item.ok && item.inspection?.repair_required
      ? [{ path: item.path, repair_types: item.inspection.repair_types ?? [] }]
      : []);
    if (pending.length) setRepairPrompt(pending);
  }

  async function repairDetectedComics() {
    const pending = repairPrompt;
    const updates = new Map<string, Inspection>();
    const completedMigrations: Parameters<typeof summarizeAutomaticMigrations>[0] = [];
    let currentPath = pending[0]?.path ?? "";
    const activityId = startActivity("Metadata migration", `Migrating metadata in ${pending.length} comic(s)`);
    try {
      for (const item of pending) {
        currentPath = item.path;
        const response = await fetch("/api/comics/repair-metadata", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ path: item.path }),
        });
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.detail ?? ("Unable to migrate " + item.path));
        updates.set(item.path, payload.inspection as Inspection);
        completedMigrations.push({
          path: item.path,
          ok: true,
          inspection: payload.inspection,
        });
      }
      setResults((current) => current.map((item) => {
        const inspection = updates.get(item.path);
        if (!inspection) return item;
        const record = item.record ? rebaseComicRecord(item.record, item.path, inspection) : createComicRecord(item.path, inspection);
        return { ...item, inspection: record.inspection, record };
      }));
      setRepairPrompt([]);
      const summary = summarizeAutomaticMigrations(completedMigrations);
      finishActivity(
        activityId,
        "success",
        `Metadata migration completed for ${summary?.count ?? pending.length} comic(s)`,
        summary?.detail ?? "No metadata migration changes were required.",
      );
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : "Unable to complete metadata migration.";
      const summary = summarizeAutomaticMigrations(completedMigrations);
      finishActivity(
        activityId,
        "error",
        "Metadata migration failed",
        [summary?.detail, currentPath ? `File: ${currentPath} · ${message}` : message].filter(Boolean).join("\n\n"),
      );
      throw reason;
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

  async function previewRenames() {
    const paths = [...bulkSelection];
    if (!paths.length) return;
    const requestId = ++renamePreviewRequestRef.current;
    setRenameBusy(true); setRenameError(null);
    try {
      const response = await fetch("/api/comics/rename-preview", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ paths, format: renameJobFormat, issue_padding: Number(renameJobIssuePadding), volume_padding: Number(renameJobVolumePadding), filename_overrides: renameFilenameOverrides }) });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Unable to preview filenames.");
      if (requestId === renamePreviewRequestRef.current) setRenamePreview(payload.results ?? []);
    } catch (reason) {
      if (requestId === renamePreviewRequestRef.current) setRenameError(reason instanceof Error ? reason.message : "Unable to preview filenames.");
    } finally {
      if (requestId === renamePreviewRequestRef.current) setRenameBusy(false);
    }
  }

  // Batch rapid manual filename edits into one backend preview request.
  useEffect(() => {
    if (!renameOpen || !Object.keys(renameFilenameOverrides).length || !bulkSelection.size) return;
    const timeout = window.setTimeout(() => {
      void previewRenames();
    }, 400);
    return () => window.clearTimeout(timeout);
  }, [renameFilenameOverrides, renameOpen]);

  async function applyRenames() {
    const paths = [...bulkSelection];
    if (!paths.length || !renamePreview.some((item) => item.ok && !item.unchanged) || renamePreview.some((item) => !item.ok)) return;
    const preview = renamePreview;
    setRenameBusy(true); setRenameError(null);
    handleWorkspaceOperationBusyChange("rename", true);
    const activityId = startActivity("Rename", `Preparing to rename ${preview.filter((item) => item.ok && !item.unchanged).length} comics`);
    updateActivity(activityId, { message: `Renaming ${paths.length} selected comics`, detail: "Applying the validated filename preview" });
    try {
      const response = await fetch("/api/comics/rename", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ paths, format: renameJobFormat, issue_padding: Number(renameJobIssuePadding), volume_padding: Number(renameJobVolumePadding), filename_overrides: renameFilenameOverrides }) });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Rename operation failed.");
      if (!payload.ok) { setRenamePreview(payload.results ?? []); throw new Error("A destination is no longer available. Review the updated preview."); }
      const renamed = new Map<string, string>((payload.renamed ?? []).map((item: any) => [String(item.old_path), String(item.path)] as [string, string]));
      setIdentifiedMatches((current) => {
        let next = current;
        for (const [oldPath, newPath] of renamed) {
          const match = current[oldPath];
          if (!match) continue;
          if (next === current) next = { ...current };
          next[newPath] = match;
          delete next[oldPath];
        }
        return next;
      });
      await Promise.all([...renamed.entries()].map(([oldPath, newPath]) => movePageNames(oldPath, newPath)));
      setResults((current) => current.map((item) => {
        const nextPath = renamed.get(item.path);
        return nextPath ? { ...item, path: nextPath, record: item.record ? updateComicRecordPath(item.record, nextPath) : undefined } : item;
      }));
      if (activeResultPath && renamed.has(activeResultPath)) setActiveResultPath(renamed.get(activeResultPath) as string);
      setBulkSelection(new Set([...renamed.values(), ...preview.filter((item: any) => item.unchanged).map((item: any) => String(item.path))])); setRenamePreview([]); setRenameFilenameOverrides({}); setRenameOpen(false);
      const unchangedCount = preview.filter((item: any) => item.unchanged).length;
      finishActivity(activityId, "success", `Rename completed: ${renamed.size} comics renamed`, `${renamed.size} renamed, ${unchangedCount} unchanged`);
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : "Rename operation failed.";
      finishActivity(activityId, "error", "Rename failed", message);
      setRenameError(message);
    }
    finally {
      setRenameBusy(false);
      handleWorkspaceOperationBusyChange("rename", false);
    }
  }

  function updateRenameFilename(path: string, value: string, extension: string) {
    setRenameFilenameOverrides((current) => ({ ...current, [path]: value }));
    setRenamePreview((current) => current.map((item) => item.path === path
      ? { ...item, new_name: value + extension, ok: false, unchanged: false, error: "Refresh preview to validate this filename." }
      : item));
  }

  function renderRenamePreviewRows() {
    return renamePreview.length > 0 && (
      <div className="rename-preview-list">
        {renamePreview.map((item) => {
          const generatedName = String(item.new_name ?? item.old_name ?? item.path.split("/").pop() ?? "");
          const extension = generatedName.slice(generatedName.lastIndexOf("."));
          const generatedStem = extension ? generatedName.slice(0, -extension.length) : generatedName;
          const value = renameFilenameOverrides[item.path] ?? generatedStem;
          const oldName = item.old_name ?? item.path.split("/").pop();
          return (
            <div className="rename-preview-row" key={item.path}>
              <div className="rename-preview-names">
                <strong>{oldName}</strong>
                <label className="rename-preview-edit">
                  <input aria-label={`New filename for ${oldName}`} value={value} disabled={renameBusy || !item.old_name} onChange={(event) => updateRenameFilename(item.path, event.target.value, extension)} />
                  <span className="rename-preview-extension">{extension}</span>
                </label>
              </div>
              <small className={item.unchanged ? "rename-unchanged" : item.ok ? "rename-ready" : "rename-conflict"}>{item.unchanged ? "Unchanged" : item.ok ? "Ready" : item.error}</small>
            </div>
          );
        })}
      </div>
    );
  }

  const renderWorkspaceNavigation = (isMobile = false, options: readonly MenuEntry[] = MAIN_WORKSPACE_MENU_OPTIONS) => {
    const { visible, overflow } = getResponsiveWorkspaceMenu(workspaceMenuVisibleCount, options);
    const MoreIcon = MORE_MENU_PRESENTATION.icon;
    const renderOption = (option: MenuOption, inMenu = false) => {
      const Icon = option.icon;
      const isActive = option.id === "home"
        ? mobileNavActive === "home" && desktopSection === "edit"
        : option.id === "edit"
          ? mobileNavActive === "edit" && desktopSection === "edit"
          : option.id === "identify"
            ? identifyOpen
            : option.id === "tags"
              ? editTagsMenuOpen
              : desktopSection === option.id;
      const startDisabled = desktopSection === "rename"
        ? renameBusy || !renamePreview.some((item) => item.ok && !item.unchanged) || renamePreview.some((item) => !item.ok)
        : workspaceStartDisabled;
      const disabled = workspaceNavigationLocked
        || (option.id === "identify" && (!activeResult?.ok || !activeResult.inspection || identifyBusy || identifyOpen))
        || (option.id === "tags" && (!activeResultPath || !activeResult?.ok || !activeResult.inspection))
        || (option.id === "save" && (!activeResult?.ok || !activeResult.inspection || !hasPendingMetadata(activeResult.path) || savingAllPending))
        || (option.id === "start" && startDisabled)
        || (option.id === "refresh-preview" && (desktopSection === "rename" ? renameBusy || !bulkSelection.size : workspaceRefreshDisabled));
      if (option.id === "start") return <StartButton key={option.id}
        dataWorkspaceOption={option.id}
        className={`workspace-menu-start${disabled ? "" : " is-ready"}`}
        disabled={disabled}
        loading={desktopSection === "auto-run" ? autoRunRunning : desktopSection === "rename" ? renameBusy : activeWorkspaceOperations.size > 0}
        loadingLabel="Starting..."
        onClick={() => { if (inMenu) setMoreMenuOpen(false); runMenuOption(option.id); }}
      />;
      return <button key={option.id} type="button" role={inMenu ? "menuitem" : undefined}
        data-workspace-option={option.id}
        data-workspace-visible-option={!inMenu ? option.id : undefined}
        className={isActive ? "active" : ""}
        aria-current={isActive ? "page" : undefined}
        disabled={disabled}
        onClick={() => { if (inMenu) setMoreMenuOpen(false); runMenuOption(option.id); }}
      ><Icon size={18} /><span>{option.label}</span></button>;
    };
    return <>
      {visible.map((option) => renderOption(option))}
      {overflow.length > 0 && <div className="workspace-more-container">
        <button type="button" className={moreMenuOpen || overflow.some((option) => option.id === desktopSection || (option.id === "home" && mobileNavActive === "home") || (option.id === "edit" && mobileNavActive === "edit")) ? "active" : ""}
          aria-haspopup="menu" aria-expanded={moreMenuOpen}
          aria-current={overflow.some((option) => option.id === desktopSection || (option.id === "home" && mobileNavActive === "home") || (option.id === "edit" && mobileNavActive === "edit")) ? "page" : undefined}
          disabled={workspaceNavigationLocked} onClick={() => runMenuOption("more")}>
          <MoreIcon size={18} /><span>{MORE_MENU_PRESENTATION.label}</span>
        </button>
        {moreMenuOpen && <div className="workspace-more-menu" role="menu" aria-label="More workspace options">
          {overflow.map((option) => renderOption(option, true))}
        </div>}
      </div>}
      <div ref={isMobile ? mobileWorkspaceMeasureRef : desktopWorkspaceMeasureRef}
        className={`workspace-nav-measure ${isMobile ? "mobile-bottom-nav main-menu" : "desktop-workspace-nav"}`}
        aria-hidden="true">
        {(options.includes(MORE_MENU_MARKER) ? options.slice(0, options.indexOf(MORE_MENU_MARKER)) : options).map((option) => {
          const menuOption = option as MenuOption;
          const Icon = menuOption.icon;
          if (menuOption.id === "start") return <StartButton key={menuOption.id} dataWorkspaceOption={menuOption.id} disabled onClick={() => {}} />;
          return <button key={menuOption.id} type="button" tabIndex={-1} data-workspace-option={menuOption.id}>
            <Icon size={18} /><span>{menuOption.label}</span>
          </button>;
        })}
        <div className="workspace-more-container">
          <button type="button" tabIndex={-1} data-workspace-more>
            <MoreIcon size={18} /><span>{MORE_MENU_PRESENTATION.label}</span>
          </button>
        </div>
      </div>
    </>;
  };

  const SettingsMenuIcon = MENU_OPTION_LIBRARY.settings.icon;

  const renderMenuOptionButton = (optionId: MenuOptionId, disabled: boolean) => {
    const option = MENU_OPTION_LIBRARY[optionId];
    const Icon = option.icon;
    const active = optionId === "identify" && identifyOpen;
    return <button type="button" className={active ? "active" : ""} aria-current={active ? "page" : undefined} disabled={disabled} onClick={() => runMenuOption(optionId)}><Icon size={18} /><span>{option.label}</span></button>;
  };

  const renderEditTagsActionButtons = () => (
    <>
      {renderMenuOptionButton("back", workspaceNavigationLocked)}
      {renderMenuOptionButton("reject-changes", workspaceNavigationLocked || !activeResult?.ok || !activeResult.inspection || !hasPendingMetadata(activeResult.path) || savingAllPending)}
      {renderMenuOptionButton("clear-all-tags", workspaceNavigationLocked || !activeResult?.ok || !activeResult.inspection || activeResult.inspection.metadata_source !== "ComicInfo.xml" || savingAllPending)}
      {renderMenuOptionButton("delete-xml", workspaceNavigationLocked || !activeResult?.ok || !activeResult.inspection || activeResult.inspection.metadata_source !== "ComicInfo.xml")}
    </>
  );

  const renderContextualWorkspaceNavigation = (isMobile = false) => editTagsMenuOpen
    ? renderEditTagsActionButtons()
    : renderWorkspaceNavigation(isMobile, activeWorkspaceMenuOptions);

  // Keep the browser/device Back button inside the mobile workspace.
  // A history entry acts as a lightweight navigation boundary, while the
  // current UI state is read from a ref so the listener never uses stale state.
  const mobileBackStateRef = useRef<any>(null);
  mobileBackStateRef.current = {
    identifyOpen, coverLightboxOpen, renameFormatEditorOpen, pickerMode,
    settingsOpen, pendingSelectionPath, pendingOpenRequest, confirmDialog,
    renameOpen, bulkEditOpen, autoRunOpen, moreMenuOpen, desktopSection,
    editTagsMenuOpen, mobileNavActive, mobileFilesOpen, workspaceNavigationLocked,
    cancelIdentification, returnToEditWorkspace, navigateBackMenuContext, navigateMenuContext,
    setCoverLightboxOpen, setRenameFormatEditorOpen, setPickerMode,
    setSettingsOpen, setPendingSelectionPath, setPendingOpenRequest,
    setConfirmDialog, setRenameOpen, setBulkEditOpen, setAutoRunOpen,
    setMoreMenuOpen, setMobileFilesOpen,
  };

  useEffect(() => {
    if (window.matchMedia("(max-width: 680px)").matches) {
      window.history.pushState({ comicForgeMobileBack: true }, "", window.location.href);
    }
    const handlePopState = () => {
      if (!window.matchMedia("(max-width: 680px)").matches) return;
      const state = mobileBackStateRef.current;
      if (!state) return;

      if (state.workspaceNavigationLocked) {
        window.history.pushState({ comicForgeMobileBack: true }, "", window.location.href);
        return;
      }
      const hasInAppBackAction = Boolean(
        state.identifyOpen || state.coverLightboxOpen || state.renameFormatEditorOpen
        || state.pickerMode || state.settingsOpen || state.pendingSelectionPath
        || state.pendingOpenRequest || state.confirmDialog
        || state.moreMenuOpen || state.editTagsMenuOpen
        || (state.desktopSection !== "edit" && !state.mobileFilesOpen)
        || (state.mobileNavActive === "edit" && !state.mobileFilesOpen)
      );
      // Only keep the user inside the app when there is another in-app view
      // to return to. At the root screen, let the browser perform normal Back.
      if (!hasInAppBackAction) return;
      window.history.pushState({ comicForgeMobileBack: true }, "", window.location.href);

      if (state.identifyOpen) state.cancelIdentification();
      else if (state.coverLightboxOpen) state.setCoverLightboxOpen(false);
      else if (state.renameFormatEditorOpen) state.setRenameFormatEditorOpen(false);
      else if (state.pickerMode) state.setPickerMode(null);
      else if (state.settingsOpen) state.setSettingsOpen(false);
      else if (state.pendingSelectionPath) state.setPendingSelectionPath(null);
      else if (state.pendingOpenRequest) state.setPendingOpenRequest(null);
      else if (state.confirmDialog) state.setConfirmDialog(null);
      else if (state.moreMenuOpen) state.setMoreMenuOpen(false);
      else if (state.desktopSection !== "edit" && !state.mobileFilesOpen) state.returnToEditWorkspace();
      else if (state.editTagsMenuOpen) state.navigateBackMenuContext();
      else if (state.mobileNavActive === "edit" && !state.mobileFilesOpen) {
        state.setMobileFilesOpen(true);
        state.navigateMenuContext("main");
      }
    };
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  return (
    <main className={"app-shell" + (mobileFilesOpen ? " mobile-files-open" : " mobile-details-open") + (desktopSection !== "edit" ? " bulk-selection-mode" : "")}>
      {repairPrompt.length > 0 && (
        <ConfirmDialog
          title="Embedded metadata needs updating"
          description={`${repairPrompt.some((item) => item.repair_types.includes("legacy_metadata")) ? "ComicForge found metadata stored in an older embedded format. Migration does not wipe embedded metadata. It moves the existing information from that outdated storage container into the current ComicInfo.xml standard, preserving the metadata." : "ComicForge found multiple embedded ComicInfo.xml files. Normalization keeps the newest copy and places it at the root-level ComicInfo.xml standard."}${repairPrompt.some((item) => item.repair_types.includes("legacy_metadata") && item.repair_types.includes("duplicate_comicinfo")) ? " It will also keep the newest ComicInfo.xml copy and normalize its location." : ""} No archive is changed unless you choose Migrate. Enabling Auto Migration only affects future inspections, it does not change this comic.`}
          actionLayout="icon"
          actions={[
            { label: "Migrate", icon: ArrowRightLeft, variant: "primary", onClick: repairDetectedComics },
            { label: "Open", icon: BookOpen, variant: "secondary", onClick: () => setRepairPrompt([]) },
            { label: autoRepair ? "Auto Migration On" : "Auto Migration", icon: Repeat, variant: "secondary", disabled: autoRepair, onClick: async () => { await saveAutoRepairSetting(true); } },
          ]}
          onClose={() => setRepairPrompt([])}
        />
      )}
      {pendingSelectionPath && (
        <ConfirmDialog
          title="Unsaved metadata changes"
          description="This comic has unsaved metadata changes. Save them before adding it to the Bulk Edit, Rename, or Move selection?"
          actions={[
            {
              label: "Save Changes & Select",
              variant: "primary",
              disabled: savingAllPending || !hasPendingMetadata(pendingSelectionPath),
              onClick: async () => {
                const path = pendingSelectionPath;
                const savedPath = await savePendingMetadataForSelection(path);
                if (!savedPath) return;
                if (bulkSelection.size >= maxBulkComicItems) {
                  setError(`You can select up to ${maxBulkComicItems} comics at a time.`);
                } else {
                  setBulkSelection((current) => new Set(current).add(savedPath));
                }
                setPendingSelectionPath(null);
              },
            },
            {
              label: "Don't Select",
              variant: "secondary",
              disabled: savingAllPending,
              onClick: () => setPendingSelectionPath(null),
            },
          ]}
          onClose={() => { if (!savingAllPending) setPendingSelectionPath(null); }}
        />
      )}
      {pendingOpenRequest && (
        <ConfirmDialog
          title="Unsaved metadata changes"
          description={`You have ${pendingMetadataCount} comic(s) with unsaved changes. Choose how to handle them before opening the new selection.`}
          actions={[
            {
              label: "Save Changes & Continue",
              variant: "primary",
              disabled: savingAllPending || pendingMetadataCount === 0,
              onClick: async () => {
                const request = pendingOpenRequest;
                const saved = await saveAllPendingMetadata();
                if (!saved || !request) return;
                setPendingOpenRequest(null);
                if (request.kind === "files") void inspectPaths(request.paths, true);
                else void inspectDirectory(true);
              },
            },
            {
              label: "Discard Changes & Continue",
              variant: "danger",
              disabled: savingAllPending,
              onClick: () => {
                const request = pendingOpenRequest;
                discardAllComicChanges();
                setPendingOpenRequest(null);
                if (request.kind === "files") void inspectPaths(request.paths, true);
                else void inspectDirectory(true);
              },
            },
            {
              label: "Cancel",
              variant: "secondary",
              disabled: savingAllPending,
              onClick: () => setPendingOpenRequest(null),
            },
          ]}
          onClose={() => { if (!savingAllPending) setPendingOpenRequest(null); }}
        />
      )}
      {confirmDialog === "clear-cache" && (
        <ConfirmDialog
          title="Clear all application cache?"
          description="This removes all application cache entries. Comic files, settings, and backups will not be affected."
          role="alertdialog"
          actions={[
            { label: "Cancel", variant: "secondary", onClick: () => setConfirmDialog(null) },
            { label: "Clear All Cache", variant: "danger", onClick: async () => { setConfirmDialog(null); await runCacheAction("/api/cache", "DELETE"); } },
          ]}
          onClose={() => setConfirmDialog(null)}
        />
      )}
      {confirmDialog === "rename" && (
        <ConfirmDialog
          title="Rename selected comic files?"
          description="Rename the selected comic files using the previewed format? Existing files will never be overwritten."
          role="alertdialog"
          actions={[
            { label: "Cancel", variant: "secondary", onClick: () => setConfirmDialog(null) },
            { label: "Rename Files", variant: "danger", onClick: () => { setConfirmDialog(null); void applyRenames(); } },
          ]}
          onClose={() => setConfirmDialog(null)}
        />
      )}
      {settingsOpen && (
        <div className="modal-backdrop settings-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) closeSettings(); }}>
          <section className="detail-modal cache-modal settings-modal" role="dialog" aria-modal="true" aria-labelledby="settings-title">
            <header className="modal-header"><div><p className="eyebrow">APPLICATION PREFERENCES</p><h2 id="settings-title">Settings</h2><p className="modal-subtitle">Manage cache and file naming preferences.</p></div><button className="icon-button" aria-label="Close settings" onClick={closeSettings}><X size={19} /></button></header>
            <nav className="modal-tabs" aria-label="Settings sections">
              <button className={settingsTab === "cache" ? "active" : ""} onClick={() => { setSettingsTab("cache"); void loadCacheStats(); }}><Database size={14} /> Cache</button>
              <button className={settingsTab === "renaming" ? "active" : ""} onClick={() => setSettingsTab("renaming")}>File renaming</button>
              <button className={settingsTab === "inspection" ? "active" : ""} onClick={() => setSettingsTab("inspection")}>Inspection</button>
            </nav>
            {settingsTab === "cache" ? <>
              <div className="modal-content">
                {cacheError && <p className="error-message" role="alert">{cacheError}</p>}
                {cacheStats ? <><div className="cache-summary"><div><span>Cached payload</span><strong>{formatSize(cacheStats.total_bytes)}</strong></div><div><span>Database on disk</span><strong>{formatSize(cacheStats.database_bytes)}</strong></div><div><span>Entries</span><strong>{cacheStats.total_entries}</strong></div><div><span>Payload limit</span><strong>{formatSize(cacheStats.max_bytes)}</strong></div></div><p className="cache-location">The payload limit applies to stored cache data. Database size also includes SQLite indexes and overhead.</p>
                  <p className="cache-location">SQLite database: {cacheStats.database}<br />Last cleanup: {cacheStats.last_cleanup_at ? new Date(cacheStats.last_cleanup_at).toLocaleString() : "Not yet run"}</p>
                  <div className="cache-category-list">{Object.entries(cacheStats.categories).map(([category, info]) => <div className="cache-category" key={category}><div><strong>{category.replace(/_/g, " ")}</strong><span>{info.entries} entries · {formatSize(info.bytes)} · {info.retention_days} day retention</span></div><button className="secondary-button" disabled={cacheBusy || info.entries === 0} onClick={() => void runCacheAction("/api/cache/" + category, "DELETE")}>Clear</button></div>)}</div>
                </> : <p className="muted">{cacheBusy ? "Loading cache information..." : "Cache information is unavailable."}</p>}
              </div>
              <footer className="modal-footer cache-footer"><button className="secondary-button" disabled={cacheBusy} onClick={() => void runCacheAction("/api/cache/cleanup", "POST")}>{cacheBusy ? "Working..." : "Run cleanup now"}</button><button className="secondary-button danger-button" disabled={cacheBusy || !cacheStats?.total_entries} onClick={() => setConfirmDialog("clear-cache")}>Clear all cache</button></footer>
            </> : settingsTab === "renaming" ? <div className="modal-content settings-section">
              <h3>Filename format</h3><p className="muted">Build filenames from ComicInfo metadata. The original archive extension is preserved.</p>
              <label className="metadata-editor-field">Format<input ref={renameFormatInputRef} maxLength={applicationContract.rename.format_max_length} value={renameFormat} onChange={(event) => setRenameFormat(event.target.value)} placeholder={applicationContract.rename.default_format} /></label>
              <label className="metadata-editor-field">Issue number padding<select value={issuePadding} onChange={(event) => setIssuePadding(event.target.value)}>{applicationContract.rename.padding_values.map((value) => <option key={value} value={String(value)}>{value === 0 ? "None" : `${value} digits`}</option>)}</select></label>
              <label className="metadata-editor-field">Volume number padding<select value={volumePadding} onChange={(event) => setVolumePadding(event.target.value)}>{applicationContract.rename.padding_values.map((value) => <option key={value} value={String(value)}>{value === 0 ? "None" : `${value} digits`}</option>)}</select></label>
              <p className="cache-location">Settings: {renameSettingsStatus === "loading" ? "Loading..." : renameSettingsStatus === "saving" ? "Saving..." : renameSettingsStatus === "saved" ? "Saved" : "Save failed"}</p>
              <div className="rename-field-tokens" aria-label="Insert filename fields">
                <span>Insert field:</span>
                {(["series", "year", "volume", "issue", "title", "publisher"] as const).map((field) => (
                  <button key={field} type="button" className="rename-field-token" onClick={() => {
                    const input = renameFormatInputRef.current;
                    const start = input?.selectionStart ?? renameFormat.length;
                    const end = input?.selectionEnd ?? start;
                    const token = `{${field}}`;
                    const next = renameFormat.slice(0, start) + token + renameFormat.slice(end);
                    setRenameFormat(next);
                    window.requestAnimationFrame(() => {
                      if (!input) return;
                      input.focus();
                      const cursor = start + token.length;
                      input.setSelectionRange(cursor, cursor);
                    });
                  }}>{`{${field}}`}</button>
                ))}
              </div>
              <p className="cache-location">Live example (sample metadata): <strong>{renameExample}</strong></p>
              <p className="muted">The example uses the same formatting and filename-safety rules as an actual rename. Missing sample metadata fields are left blank.</p>
            </div> : <div className="modal-content settings-section">
              <h3>ComicVine identification</h3>
              <p className="muted">Choose which ComicInfo field receives the matched ComicVine volume name after you accept a match.</p>
              <label className="auto-repair-setting">
                <span><strong>Use ComicVine name for Official Series</strong><small>When enabled, keep Series unchanged and place the matched ComicVine volume name in OfficialSeries. When disabled, update Series with the matched name.</small></span>
                <input type="checkbox" role="switch" aria-label="Use ComicVine name for Official Series" checked={comicVineMatchToOfficialSeries} disabled={comicVineMatchDestinationSaving || !renameSettingsLoaded} onChange={(event) => void saveComicVineMatchDestination(event.target.checked)} />
              </label>
              {comicVineMatchDestinationError && <p className="error-message" role="alert">{comicVineMatchDestinationError}</p>}
              <p className="cache-location">Default: Off. This preference applies to Manual Identify and Auto Run.</p>
              <div className="settings-section-divider" />
              <h3>Automatic metadata migration</h3>
              <p className="muted">When enabled, inspection automatically moves metadata from older embedded storage formats into the current ComicInfo.xml standard. Existing embedded metadata is migrated, not wiped.</p>
              <label className="auto-repair-setting">
                <span><strong>Auto Migration</strong><small>Automatically migrate legacy embedded metadata and normalize duplicate ComicInfo.xml entries during inspection.</small></span>
                <input type="checkbox" role="switch" aria-label="Auto Repair" checked={autoRepair} disabled={autoRepairSaving || !renameSettingsLoaded} onChange={(event) => void saveAutoRepairSetting(event.target.checked).catch(() => {})} />
              </label>
              {autoRepairError && <p className="error-message" role="alert">{autoRepairError}</p>}
              <p className="cache-location">When Off, ComicForge asks before changing an archive. You can migrate an individual comic or open it without changing the archive.</p>
            </div>}
          </section>
        </div>
      )}
      <section className="content workspace-content">
        <header className="topbar workspace-topbar">
          <div className="brand brand-stack"><div className="brand-title"><div className="brand-mark"><BookOpen size={21} /></div><span>{apiStatus?.product_name ?? "Application"}</span>{apiStatus?.version && <small className="brand-version">v{apiStatus.version}</small>}</div><div className="connection"><span className={apiStatus ? "status-dot online" : "status-dot"} />{apiStatus ? "API connected" : apiError ? "API unavailable" : "Connecting"}</div></div>
          <ActivityCenter />
          <nav className="menu-actions" aria-label="Main menu">
            <button className="icon-button header-icon-button" aria-label={MENU_OPTION_LIBRARY.settings.label} title={MENU_OPTION_LIBRARY.settings.label} disabled={workspaceNavigationLocked} onClick={() => runMenuOption("settings")}><SettingsMenuIcon size={18} /></button>
          </nav>
        </header>

          <nav ref={desktopWorkspaceNavRef} className="desktop-workspace-nav" aria-label="Desktop workspace">{renderContextualWorkspaceNavigation(false)}</nav>

        {error && <p className="error-message" role="alert">{error}</p>}
        <section
          className={"workspace-columns" + (workspaceNavigationLocked ? " auto-run-locked" : "") + (!isDesktop && mobileFilesOpen ? " mobile-file-drawer-open" : "")}
          onTouchStart={(event: TouchEvent<HTMLElement>) => {
            if (isDesktop || workspaceNavigationLocked || !event.touches.length) return;
            const touch = event.touches[0];
            if (mobileFilesOpen || touch.clientX <= 48) mobileFileDrawerTouchStartRef.current = { x: touch.clientX, y: touch.clientY };
            else mobileFileDrawerTouchStartRef.current = null;
          }}
          onTouchEnd={(event: TouchEvent<HTMLElement>) => {
            if (isDesktop || workspaceNavigationLocked) return;
            const startTouch = mobileFileDrawerTouchStartRef.current;
            const touch = event.changedTouches[0];
            mobileFileDrawerTouchStartRef.current = null;
            if (!startTouch || !touch || Math.abs(touch.clientY - startTouch.y) >= 90) return;
            const deltaX = touch.clientX - startTouch.x;
            if (!mobileFilesOpen && startTouch.x <= 48 && deltaX > 64) setMobileFilesOpen(true);
            else if (mobileFilesOpen && deltaX < -64) setMobileFilesOpen(false);
          }}
          onTouchCancel={() => { mobileFileDrawerTouchStartRef.current = null; }}>
          {!isDesktop && mobileFilesOpen && <button
            type="button"
            className="mobile-file-drawer-backdrop"
            aria-label="Close file selection"
            onClick={() => setMobileFilesOpen(false)}
          />}
          {!isDesktop && <button
            type="button"
            className={"mobile-file-drawer-handle" + (mobileFilesOpen ? " is-open" : "")}
            aria-label={mobileFilesOpen ? "Close file selection" : "Open file selection"}
            aria-controls="mobile-file-selection-drawer"
            aria-expanded={mobileFilesOpen}
            title={mobileFilesOpen ? "Close file selection" : "Open file selection"}
            onClick={() => setMobileFilesOpen((open) => !open)}
          ><span className="mobile-file-drawer-grip">{mobileFilesOpen ? <ChevronLeft size={17} aria-hidden="true" /> : <ChevronRight size={17} aria-hidden="true" />}</span></button>}
          <aside
            id="mobile-file-selection-drawer"
            className={"selected-files-panel" + (!isDesktop && mobileFilesOpen ? " mobile-drawer-open" : "")}
            aria-label="File selection"
            style={workspaceNavigationLocked ? { pointerEvents: "none", opacity: 0.55 } : undefined}
          >
            <div className="column-heading selected-files-heading">
              <div className="selected-files-heading-top">
                <div><p className="eyebrow">SELECTION</p><h2>{desktopSection === "edit" ? "Select File for Edit" : "Select Files for Action"}</h2></div>
                <span className="count-pill">{results.length}</span>
              </div>
              <div className="select-files-actions" aria-label="Choose comics">
                <button type="button" className="primary-button" disabled={workspaceNavigationLocked} onClick={() => openPicker("files")}><FilePlus2 size={15} /> Open files</button>
                <button type="button" className="primary-button" disabled={workspaceNavigationLocked} onClick={() => openPicker("directory")}><FolderOpen size={15} /> Open dir</button>
              </div>
            </div>
            {results.length > 0 && (
              <div className="bulk-selection-toolbar">
                {pendingMetadataCount >= 2 && <button className="secondary-button pending-save-all-button" onClick={() => void saveAllPendingMetadata()} disabled={savingAllPending}>
                  <Save size={14} /> {savingAllPending ? "Saving pending..." : "Save All (" + pendingMetadataCount + ")"}
                </button>}
                <span className="mobile-selection-count">{selectedBulkCount} selected</span>
                {desktopSection !== "edit" && <button type="button" className="secondary-button select-all-files-button selection-icon-button" title="Select All" aria-label="Select All" disabled={fileSelectionActionsDisabled} onClick={() => {
                  const validResults = results.filter((item) => item.ok && item.inspection);
                  if (desktopSection === "auto-run") {
                    setBulkSelection(new Set(validResults.slice(0, maxBulkComicItems).map((item) => item.path)));
                    if (validResults.length > maxBulkComicItems) setError(`Select up to ${maxBulkComicItems} comics at a time.`);
                    setPendingSelectionPath(null);
                    return;
                  }
                  const cleanPaths = validResults.filter((item) => !hasPendingMetadata(item.path)).map((item) => item.path);
                  setBulkSelection(new Set(cleanPaths.slice(0, maxBulkComicItems)));
                  if (cleanPaths.length > maxBulkComicItems) setError(`Select up to ${maxBulkComicItems} comics at a time.`);
                  const firstPending = validResults.find((item) => hasPendingMetadata(item.path));
                  if (firstPending) setPendingSelectionPath(firstPending.path);
                }}><ListChecks size={18} aria-hidden="true" /></button>}
                {desktopSection !== "edit" && <button type="button" className="secondary-button clear-file-selection-button selection-icon-button" title="Clear Selection" aria-label="Clear Selection" disabled={fileSelectionActionsDisabled || !bulkSelection.size} onClick={() => setBulkSelection(new Set())}><ListX size={18} aria-hidden="true" /></button>}
              </div>
            )}
            {results.length ? (
              <>
              <div
                className="selected-file-list"
                ref={selectedFileListRef}
                onKeyDown={(event) => {
                  if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
                  if ((event.target as HTMLElement).tagName === "INPUT") return;
                  const currentIndex = results.findIndex((item) => item.path === activeResult?.path);
                  const nextIndex = event.key === "ArrowDown"
                    ? Math.min(results.length - 1, Math.max(0, currentIndex) + 1)
                    : Math.max(0, (currentIndex < 0 ? 0 : currentIndex) - 1);
                  if (nextIndex === currentIndex || !results[nextIndex]) return;
                  event.preventDefault();
                  const nextItem = results[nextIndex];
                  resetIdentifySession();
                  setActiveResultPath(nextItem.path);
                  setSelectedResultsPage(Math.floor(nextIndex / selectedResultsPageSize));
                  window.setTimeout(() => selectedFileListRef.current
                    ?.querySelector<HTMLButtonElement>(`[data-file-index="${nextIndex}"]`)
                    ?.focus(), 0);
                }}
                aria-label="Selected comics. Use the up and down arrow keys to navigate files."
              >
                {visibleResults.map((item) => {
                  const itemMetadata = item.record?.metadata ?? {};
                  const itemDetails = [
                    String(itemMetadata.series ?? "").trim(),
                    itemMetadata.issue_number ? "#" + String(itemMetadata.issue_number).trim() : "",
                    String(itemMetadata.year ?? "").trim(),
                  ].filter(Boolean).join(" · ");
                  return (
                  <div className={"selected-file-row" + (activeResult?.path === item.path ? " active" : "") + (desktopSection !== "edit" && bulkSelection.has(item.path) ? " selected-for-action" : "") + (hasPendingMetadata(item.path) ? " pending-save" : "")} key={item.path}>
                    <button
                      type="button"
                      className="selected-file"
                      data-file-index={results.indexOf(item)}
                      aria-pressed={desktopSection === "edit" ? activeResult?.path === item.path : bulkSelection.has(item.path)}
                      disabled={!item.ok || !item.inspection}
                      onClick={() => {
                        if (desktopSection === "edit") {
                          setActiveResultPath(item.path);
                          setSelectedResultsPage(Math.floor(results.indexOf(item) / selectedResultsPageSize));
                          return;
                        }
                        if (bulkSelection.has(item.path)) {
                          setBulkSelection((current) => {
                            const next = new Set(current);
                            next.delete(item.path);
                            return next;
                          });
                          return;
                        }
                        if (hasPendingMetadata(item.path) && desktopSection !== "auto-run") {
                          setPendingSelectionPath(item.path);
                          return;
                        }
                        if (bulkSelection.size >= maxBulkComicItems) {
                          setError(`You can select up to ${maxBulkComicItems} comics at a time.`);
                        } else {
                          setBulkSelection((current) => new Set(current).add(item.path));
                        }
                      }}
                    >
                      <span className="selected-file-thumbnail" aria-hidden="true">
                        <FileArchive className="selected-file-thumbnail-icon" size={18} />
                        {item.ok && item.inspection && <img
                          src={"/api/comics/cover-preview?path=" + encodeURIComponent(item.path) + "&v=" + coverPreviewRevision}
                          alt=""
                          loading="lazy"
                          decoding="async"
                          onError={(event) => { event.currentTarget.hidden = true; }}
                        />}
                      </span>
                      <span className="selected-file-copy">
                        <strong>{item.path.split("/").pop()}</strong>
                        {itemDetails && <small>{itemDetails}</small>}
                      </span>
                      {desktopSection === "auto-run" && autoRunStatuses[item.path] && <span className={"auto-run-file-status " + autoRunStatuses[item.path].toLowerCase().replace(/\s+/g, "-")}>{autoRunStatuses[item.path]}</span>}
                      {item.ok && <CheckCircle2 size={15} className="file-valid" />}
                    </button>
                    {desktopSection === "edit" && hasPendingMetadata(item.path) && (
                      <button
                        type="button"
                        className="change-diagnostic-trigger"
                        aria-label="Why is this comic marked as changed?"
                        title="Why is this comic marked as changed?"
                        onClick={() => setChangeDiagnosticPath(item.path)}
                      >
                        <Info size={16} />
                      </button>
                    )}
                    {!item.ok && <span className="inspection-error-indicator" role="img" aria-label="Inspection failed"><X size={15} className="file-invalid" /></span>}
                  </div>
                  );
                })}
              </div>
              {selectedResultsPageCount > 1 && <div className="picker-toolbar selected-list-pagination">
                <span className="muted">Showing {selectedResultsPage * selectedResultsPageSize + 1}-{Math.min(results.length, (selectedResultsPage + 1) * selectedResultsPageSize)} of {results.length}</span>
                <button type="button" className="secondary-button" disabled={selectedResultsPage === 0} onClick={() => setSelectedResultsPage((page) => Math.max(0, page - 1))}>Previous</button>
                <button type="button" className="secondary-button" disabled={selectedResultsPage + 1 >= selectedResultsPageCount} onClick={() => setSelectedResultsPage((page) => Math.min(selectedResultsPageCount - 1, page + 1))}>Next</button>
              </div>}
              </>
            ) : (
              <div className="empty-selection"><Folder size={30} /><strong>No comics selected</strong><span>Use Open files to choose individual issues, or Open dir to inspect a folder recursively.</span></div>
            )}
          </aside>

          <section className={"metadata-panel" + (saveFlash ? " save-flash" : "")} onTouchStart={handleMobileEditTouchStart} onTouchEnd={handleMobileEditTouchEnd} onTouchCancel={() => { mobileSwipeStartRef.current = null; }}>
            {desktopSection === "edit" ? identifyOpen ? (
        <section className={"identify-workspace" + (identifyStage === "review" ? " identify-review-stage" : "")} aria-labelledby="identify-title">
            <header className="identify-head">
              <div><p className="eyebrow" id="identify-title">{identifyStage === "series" ? "STEP 1 - Choose the correct series" : identifyStage === "review" ? "STEP 3 - Review candidate match" : "COMICVINE IDENTIFICATION"}</p><p>Review candidates and confirm the correct ComicVine issue.</p></div>
              <div className="identify-head-actions">
                {identifyStage === "issues" && <button type="button" className="primary-button" disabled={!selectedIssue} onClick={() => setIdentifyStage("review")}>Review match</button>}
                {identifyStage === "review" && <button type="button" className="primary-button" disabled={!selectedVolume || !selectedIssue || identifyBusy} onClick={applyIdentifiedMatch}>Accept</button>}
                <button type="button" className="icon-button identify-close" aria-label="Close identification" title="Close identification" onClick={cancelIdentification}><X size={19} /></button>
              </div>
            </header>

            <div className="identify-workflow-steps" aria-label="Identification steps">
              <button className={identifyStage === "series" ? "active" : selectedVolume ? "complete" : ""} onClick={() => setIdentifyStage("series")}>1 <span>Series</span></button>
              <button className={identifyStage === "issues" ? "active" : selectedIssue ? "complete" : ""} disabled={!selectedVolume} onClick={() => setIdentifyStage("issues")}>2 <span>Issues</span></button>
              <button className={identifyStage === "review" ? "active" : ""} disabled={!selectedIssue} onClick={() => setIdentifyStage("review")}>3 <span>Review</span></button>
            </div>
            {comicVineRateWait && <p className="muted" role="status">
              ComicVine {comicVineRateWait.resource} request limit reached. Pausing for approximately {Math.ceil(comicVineRateWait.wait_seconds)} seconds. Identification will resume automatically.
            </p>}
            {identifyError && <p className="error-message" role="alert">{identifyError}</p>}
            <div className="identify-stage-content">
              {identifyStage === "series" && <>
                <div className="identify-stage-heading"><div><span>Compare cover art, publisher, year, issue count, and match evidence.</span></div><div className="result-layout-toggle"><button className={resultLayout === "grid" ? "active" : ""} onClick={() => setResultLayout("grid")}>Covers</button><button className={resultLayout === "list" ? "active" : ""} onClick={() => setResultLayout("list")}>List</button></div></div>
                <div className="series-search-controls">
                  <div className="series-filter-controls" data-testid="series-filter-controls">
                    <button type="button" className="icon-button series-filter-toggle" aria-label={seriesFilterOpen ? "Close result filter" : "Filter series results"} aria-expanded={seriesFilterOpen} aria-pressed={seriesFilterOpen} onClick={() => { if (seriesFilterOpen) { setSeriesFilterOpen(false); setSeriesFilterQuery(""); } else { setSeriesFilterOpen(true); } }}><Filter size={16} /></button>
                    {seriesFilterOpen && <div className="series-filter-inline" role="search" data-testid="series-filter-inline"><input type="search" aria-label="Filter displayed series results" value={seriesFilterQuery} onChange={(event) => setSeriesFilterQuery(event.target.value)} placeholder="Filter displayed results..." autoFocus /><button type="button" className="icon-button" aria-label="Dismiss result filter" onClick={() => { setSeriesFilterOpen(false); setSeriesFilterQuery(""); }}><X size={15} /></button></div>}
                  </div>
                  <form className="series-search-form" onSubmit={(event) => { event.preventDefault(); void rerunSeriesSearch(); }}><label htmlFor="series-search-query">Series search</label><input id="series-search-query" value={seriesSearchQuery} onChange={(event) => setSeriesSearchQuery(event.target.value)} placeholder="Enter series title" /><button className="secondary-button" type="submit" disabled={identifyBusy || !seriesSearchQuery.trim()}><Search size={14} /> Re-search</button></form>
                </div>
                <div className={resultLayout === "grid" ? "series-result-grid" : "series-result-list"}>
                  {previouslyTaggedCandidate && <button
                    type="button"
                    data-testid="previously-tagged-series-candidate"
                    className={"series-result-card previously-tagged-series-card" + (selectedVolume?.id === previouslyTaggedCandidate.volume?.id ? " selected" : "")}
                    onClick={() => void loadIssuesForVolume(previouslyTaggedCandidate.volume)}
                  >
                    <img src={previouslyTaggedCandidate.volume?.image?.medium_url ?? previouslyTaggedCandidate.volume?.image?.small_url ?? previouslyTaggedCandidate.volume?.image?.thumb_url ?? ""} alt="" />
                    <span className="series-result-copy">
                      <span className="previously-tagged-status"><small className="previously-tagged-label">Previously tagged</small><small className="verification-failed-badge">Failed verification</small></span>
                      <strong>{previouslyTaggedCandidate.volume?.name}</strong>
                      <small>{previouslyTaggedCandidate.volume?.start_year ?? "Year unknown"} · {previouslyTaggedCandidate.volume?.publisher?.name ?? previouslyTaggedCandidate.volume?.publisher ?? "Publisher unknown"}</small>
                      <small>{previouslyTaggedCandidate.volume?.count_of_issues ?? "?"} issues · ComicVine #{previouslyTaggedCandidate.volume?.id}{previouslyTaggedCandidate.saved_issue_id ? " · Saved issue ID " + previouslyTaggedCandidate.saved_issue_id : ""}</small>
                      <small className="series-evidence">{previouslyTaggedCandidate.verification?.reason ?? "Did not pass automatic identification checks."}</small>
                    </span>
                  </button>}
                  {filteredSeriesCandidates.map((candidate) => { const volume = candidate.volume; const selected = selectedVolume?.id === volume.id; const publisher = volume.publisher?.name ?? volume.publisher ?? "Publisher unknown"; return <button key={volume.id} className={"series-result-card" + (selected ? " selected" : "")} onClick={() => void loadIssuesForVolume(volume)}><img src={volume.image?.medium_url ?? volume.image?.small_url ?? volume.image?.thumb_url ?? ""} alt="" /><span className="series-result-copy"><strong>{volume.name}</strong><small>{volume.start_year ?? "Year unknown"} · {publisher}</small><small>{volume.count_of_issues ?? "?"} issues · ComicVine #{volume.id}</small><small className="series-evidence">{candidate.evidence?.filter((e: any) => e.score !== 0).map((e: any) => e.explanation).join(" ")}</small></span><span className="candidate-score">{candidate.score} pts</span></button>; })}
                  {normalizedSeriesFilterQuery && seriesCandidates.length > 0 && filteredSeriesCandidates.length === 0 && <p className="muted series-filter-empty" role="status">No series candidates match this filter.</p>}
                </div>
                {!seriesCandidates.length && !previouslyTaggedCandidate && <p className="muted">{identifyBusy ? "Waiting for series search..." : "No series results yet."}</p>}
              </>}
              {identifyStage === "issues" && <>
                {collectedRangeHint && <p className="collected-range-hint">The embedded Number is a collected-issue range, separate from the provider publication issue number.</p>}
                {issueCandidates.length > 0 ? <div className="issue-browser">
                  <div className="issue-browser-list" role="listbox" aria-label="Issues in selected series">
                    {issueCandidates.map((candidate) => {
                      const issue = candidate.issue;
                      const selected = selectedIssue?.id === issue.id;
                      return <button
                        key={issue.id}
                        type="button"
                        role="option"
                        aria-selected={selected}
                        className={"issue-browser-item" + (selected ? " selected" : "")}
                        onClick={() => setSelectedIssue(issue)}
                      >
                        <strong>#{issue.issue_number ?? "?"}</strong>
                        <span>{issue.name || "Untitled issue"}</span>
                        <small>{issue.cover_date ?? "Date unknown"}</small>
                        {selected && <CheckCircle2 size={16} className="file-valid" />}
                      </button>;
                    })}
                  </div>
                  <aside className="issue-cover-preview" aria-live="polite">
                    {selectedIssue ? <>
                      <div className="issue-cover-preview-image">
                        <img src={selectedIssue.image?.medium_url ?? selectedIssue.image?.small_url ?? selectedIssue.image?.thumb_url ?? ""} alt={"Cover for issue " + (selectedIssue.issue_number ?? "")} />
                      </div>
                      <div className="issue-cover-preview-details">
                        <strong>#{selectedIssue.issue_number ?? "?"}{selectedIssue.name ? " · " + selectedIssue.name : ""}</strong>
                        <span>{selectedIssue.cover_date ?? "Date unknown"}</span>
                        <small>ComicVine issue #{selectedIssue.id}</small>
                      </div>
                    </> : <p className="muted">Select an issue to view its cover.</p>}
                  </aside>
                </div> : <p className="muted">{selectedVolume ? (identifyBusy ? "Loading all issues from this series..." : "No issue records are available for this series.") : "Select a series above to continue."}</p>}
              </>}
              {identifyStage === "review" && selectedIssue && selectedVolume && <>
                <div className="identify-stage-heading"><div><span>Compare the local and ComicVine covers before using this match.</span></div></div>
                <div className="review-cover-pair"><div><span>Your comic</span><img src={activeResult ? "/api/comics/cover-preview?path=" + encodeURIComponent(activeResult.path) + "&v=" + coverPreviewRevision : ""} alt="Local comic cover" /></div><div><span>ComicVine candidate</span><img src={selectedIssue.image?.medium_url ?? selectedIssue.image?.small_url ?? selectedIssue.image?.thumb_url ?? ""} alt="Selected ComicVine issue cover" /></div></div>
                <div className="review-match-facts"><strong>{selectedVolume.name} #{selectedIssue.issue_number ?? "?"}</strong><span>{selectedVolume.publisher?.name ?? selectedVolume.publisher ?? "Publisher unknown"} · {selectedIssue.cover_date ?? "Date unknown"}</span><span>Volume ID {selectedVolume.id} · Issue ID {selectedIssue.id}</span></div>
                <p className="review-safety-note">This adds a proposal to the workspace only. The comic archive is not modified.</p>
              </>}
            </div>
            <footer className="identify-footer">
              <span>{identifyStage === "series" ? (normalizedSeriesFilterQuery ? filteredSeriesCandidates.length + " of " + seriesCandidates.length + " series candidates" : seriesCandidates.length + " series candidates") : identifyStage === "issues" ? issueCandidates.length + " issue candidates in selected series" : "Ready to propose issue ID " + selectedIssue?.id}</span>

            </footer>
        </section>
            ) : <>
            {activeResult && <div className="mobile-files-footer"><button type="button" className="secondary-button" onClick={() => { setMobileFilesOpen(true); navigateMenuContext("main"); }}><FolderOpen size={17} /> Back to file selection ({results.length})</button></div>}
            {activeResult ? (
              !activeResult.ok || !activeResult.inspection ? (
                <div className="metadata-empty-state"><p className="error-message">{activeResult.error ?? "Inspection failed."}</p></div>
              ) : (
                <>
                  <div className="column-heading detail-heading">
                    <div>
                      <p className="eyebrow">INDIVIDUAL EDITING</p>
                    </div>
                  </div>
                  {activeResult.inspection.repairs_applied?.length ? <div className="inspection-repair-notice" role="status">
                <strong>Metadata migration completed</strong>
                <span>{activeResult.inspection.repairs_applied.includes("legacy_metadata")
                  ? "Embedded metadata was moved from its older storage container into the current ComicInfo.xml standard. The metadata was preserved."
                  : "Duplicate ComicInfo.xml entries were normalized, keeping the newest embedded metadata."}</span>
              </div> : null}
              <div className="comic-summary-layout">
                    <div className="cover-column">
                      <div className={"large-cover-frame" + (loadedCoverPath === activeResult.path ? " cover-ready" : failedCoverPath === activeResult.path ? " cover-failed" : " cover-loading")} aria-busy={loadedCoverPath !== activeResult.path && failedCoverPath !== activeResult.path}>
                        {loadedCoverPath !== activeResult.path && (
                          <div className="cover-loading-placeholder" role="status" aria-label={failedCoverPath === activeResult.path ? "Comic cover unavailable" : "Loading comic cover"}>
                            <svg viewBox="0 0 220 300" aria-hidden="true">
                              <rect className="placeholder-page" x="1" y="1" width="218" height="298" rx="8" />
                              <path className="placeholder-top" d="M1 9 Q1 1 9 1 H211 Q219 1 219 9 V54 H1Z" />
                              <text className="placeholder-brand" x="110" y="35" textAnchor="middle">COMICFORGE</text>
                              <path className="placeholder-panel" d="M24 76 L196 76 L184 224 L36 224Z" />
                              <path className="placeholder-book" d="M78 120 Q110 99 142 120 V185 Q110 164 78 185Z" />
                              <path className="placeholder-book-line" d="M110 119 V179" />
                              {failedCoverPath !== activeResult.path && <circle className="placeholder-orbit" cx="110" cy="153" r="57" />}
                              <text className="placeholder-loading-text" x="110" y="260" textAnchor="middle">{failedCoverPath === activeResult.path ? "COVER UNAVAILABLE" : "LOADING COVER"}</text>
                              {failedCoverPath !== activeResult.path && (
                                <>
                                  <rect className="placeholder-progress-track" x="54" y="273" width="112" height="4" rx="2" />
                                  <rect className="placeholder-progress" x="54" y="273" width="42" height="4" rx="2" />
                                </>
                              )}
                            </svg>
                          </div>
                        )}
                        <img
                          className="cover-preview large-cover"
                          src={"/api/comics/cover-preview?path=" + encodeURIComponent(activeResult.path) + "&v=" + coverPreviewRevision}
                          alt={"Cover preview for " + activeResult.path.split("/").pop()}
                          role="button"
                          tabIndex={loadedCoverPath === activeResult.path ? 0 : -1}
                          aria-label="View larger cover preview"
                          aria-haspopup="dialog"
                          onClick={() => { if (loadedCoverPath === activeResult.path) setCoverLightboxOpen(true); }}
                          onKeyDown={(event) => {
                            if ((event.key === "Enter" || event.key === " ") && loadedCoverPath === activeResult.path) {
                              event.preventDefault();
                              setCoverLightboxOpen(true);
                            }
                          }}
                          onLoad={() => setLoadedCoverPath(activeResult.path)}
                          onError={() => setFailedCoverPath(activeResult.path)}
                        />
                      </div>
                      <span>Embedded cover</span>
                      <div className="cover-inspection-details" aria-label="Archive details">
                        <div><span>Format</span><strong>{activeResult.inspection.archive_type.toUpperCase()}</strong></div>
                        <div><span>File size</span><strong>{formatSize(activeResult.inspection.file_size_bytes)}</strong></div>
                        <div><span>Metadata source</span><strong
                          className={activeResult.inspection.metadata_schema_valid === true ? "schema-status-valid" : activeResult.inspection.metadata_schema_valid === false ? "schema-status-invalid" : "schema-status-unknown"}
                          title={activeResult.inspection.metadata_schema_valid === true
                            ? "Green: ComicInfo.xml validates against Comicsmith's current ComicInfo v2.0 schema."
                            : activeResult.inspection.metadata_schema_valid === false
                              ? "Red: ComicInfo.xml does not validate against Comicsmith's current ComicInfo v2.0 schema."
                              : "No ComicInfo.xml is available to validate."}
                        >{activeResult.inspection.metadata_source ?? "No ComicInfo.xml found"}</strong></div>
                      </div>
                    </div>
                    <section className="comic-metadata-section" aria-label="Comic metadata editor">
                  <div className="comic-metadata">
                    <MetadataEditor
                        key={activeResult.path}
                        path={activeResult.path}
                        productName={apiStatus?.product_name ?? "Application"}
                        archiveType={activeResult.inspection.archive_type}
                        metadata={activeResult.record?.metadata ?? {}}
                        originalMetadata={activeResult.record?.originalMetadata ?? {}}
                        metadataSource={activeResult.inspection.metadata_source}
                        pageNames={activePageNames}
                        coverEntry={activeResult.inspection.cover_entry ?? null}
                        proposedMetadata={identifiedMatches[activeResult.path]?.metadata ?? null}
                        selectedProposalFields={identifiedMatches[activeResult.path]?.selectedFields ?? null}
                        onProposalSelectionChange={(fields) => updateIdentifiedMatchSelectionForPath(activeResult.path, fields)}
                        issueTitleSearchControl={<div ref={comicVineSearchOptionsRef} className={`comicvine-search-preference metadata-title-search-preference${comicVineSearchOptionsOpen ? " is-open" : ""}`}>
                          <button type="button" className="comicvine-search-preference-trigger" aria-label="ComicVine search options" aria-expanded={comicVineSearchOptionsOpen} aria-controls="comicvine-title-search-options" title="ComicVine search options" onClick={() => { if (!window.matchMedia("(hover: hover) and (pointer: fine)").matches) setComicVineSearchOptionsOpen((open) => !open); }}><Search size={12} /></button>
                          <div id="comicvine-title-search-options" className="comicvine-search-preference-popover">
                            <label>
                              <span>Include Title</span>
                              <input type="checkbox" role="switch" aria-label="Include Issue title in ComicVine search" checked={comicVineSearchIncludeTitle} disabled={!renameSettingsLoaded || comicVineSearchTitleSaving} onChange={(event) => { void saveComicVineSearchPreference(event.target.checked); setComicVineSearchOptionsOpen(false); }} />
                            </label>
                            {comicVineSearchPreferenceError && <p role="alert">{comicVineSearchPreferenceError}</p>}
                          </div>
                        </div>}
                        seriesYear={activeResult.record?.seriesYear ?? null}
                        matchedSeriesYear={identifiedMatches[activeResult.path]?.volume?.start_year == null ? null : String(identifiedMatches[activeResult.path].volume.start_year)}
                        replacementCover={activeResult.record?.replacementCover ?? null}
                        saveRequest={editSaveRequest}
                        tagsActionRequest={tagsActionRequest}
                        onEdit={(updates, seriesYear) => applyComicEditById(activeResult.record!.id, {
                          updates,
                          ...(seriesYear === undefined ? {} : { seriesYear }),
                        })}
                        onCoverReplacementChange={(file) => { if (activeResult.record) setComicReplacementCover(activeResult.record.id, file); }}
                        onSave={async () => {
                          if (!activeResult.record) throw new Error("The comic record is unavailable.");
                          const saved = await saveComicRecordById(activeResult.record.id);
                          setSaveFlash(true);
                          window.setTimeout(() => setSaveFlash(false), 1100);
                          return saved;
                        }}
                        onOperationBusyChange={handleWorkspaceOperationBusyChange}
                        onSaved={async (inspection, savedPath, coverReplaced) => {
                          if (coverReplaced) {
                            setLoadedCoverPath(null);
                            setFailedCoverPath(null);
                            setCoverPreviewRevision((current) => current + 1);
                          }
                          clearIdentifiedMatchForPath(activeResult.path);
                          const nextPath = savedPath ?? activeResult.path;
                          await updateStoredInspection(activeResult.path, nextPath, inspection);
                          setSaveFlash(true);
                          window.setTimeout(() => setSaveFlash(false), 1100);
                          if (savedPath && savedPath !== activeResult.path) {
                            setActiveResultPath(savedPath);

                          } else {

                          }
                        }}
                      />
                  </div>
                    </section>
                  </div>
                </>
              )
            ) : (
              <div className="metadata-empty-state"><Search size={30} /><strong>Choose comics to edit</strong><span>Open comic archives, then select a comic from the file list to inspect its cover and embedded metadata.</span></div>
            )}
            </> : desktopSection === "auto-run" ? <div className="workspace-tool-content">{autoRunOpen ? <AutoRunModal
          embedded
          open={autoRunOpen}
          files={results.filter((item) => item.ok && item.inspection && item.record && bulkSelection.has(item.path)).map((item) => ({
            path: item.path,
            inspection: { ...item.record!.inspection, metadata: item.record!.metadata },
            startingMetadata: { ...item.record!.metadata },
            startingSeriesYear: item.record!.seriesYear,
          }))}
          productName={apiStatus?.product_name ?? "Application"}
          appVersion={apiStatus?.version ?? "0.1.0"}
          schemaVersion={apiStatus?.comicinfo_schema_version ?? "2.0"}
          onClose={() => { if (autoRunRunning) return; setAutoRunOpen(false); returnToEditWorkspace(); }}
          startRequest={workspaceStartRequest}
          onStartAvailabilityChange={setWorkspaceStartDisabled}
          onRunningChange={handleAutoRunRunningChange}
          onRemoveFromSelection={(paths) => {
            const removedPaths = new Set(paths);
            setBulkSelection((current) => {
              const next = new Set(current);
              removedPaths.forEach((path) => next.delete(path));
              return next;
            });
            setResults((current) => {
              const remaining = current.filter((item) => !removedPaths.has(item.path));
              if (activeResultPath && removedPaths.has(activeResultPath)) {
                setActiveResultPath(remaining.find((item) => item.ok)?.path ?? remaining[0]?.path ?? null);
              }
              return remaining;
            });
          }}
          onRestoreFiles={async (paths) => {
            if (results.length || !paths.length) return;
            setInspecting(true);
            try {
              const restored = await requestInspection(paths);
              // Auto Run recovery applies saved Dry Run proposals immediately after this
              // callback resolves. Publish the inspected records to the shared lookup
              // before scheduling React's state update so those edits are not dropped.
              resultsRef.current = restored;
              setResults(restored);
              setBulkSelection(new Set(paths));
              setSelectedResultsPage(0);
              setActiveResultPath(restored.find((item) => item.ok)?.path ?? restored[0]?.path ?? null);
            } finally {
              setInspecting(false);
            }
          }}
          onStatusChange={(path, status) => setAutoRunStatuses((current) => ({ ...current, [path]: status }))}
          onSaved={(originalPath, inspection, savedPath) => {
            void updateStoredInspection(originalPath, savedPath, inspection);
            setBulkSelection((current) => {
              if (!current.has(originalPath)) return current;
              const next = new Set(current);
              next.delete(originalPath);
              next.add(savedPath);
              return next;
            });
            setAutoRunStatuses((current) => ({ ...current, [savedPath]: "Saved" }));
            clearIdentifiedMatchForPath(originalPath);
            if (activeResultPath === originalPath) setActiveResultPath(savedPath);
          }}
          onDryRunChanges={(path, proposedUpdates, seriesYear) => {
            const metadata: Record<string, unknown> = {};
            for (const [field, value] of Object.entries(proposedUpdates)) {
              const text = value == null ? "" : String(value);
              if (text.trim()) metadata[field] = text;
            }
            if (!Object.keys(metadata).length) return;
            const record = getComicRecord(path);
            if (!record) return;
            applyComicEditById(record.id, { updates: metadata, seriesYear });
            setIdentifiedMatches((current) => ({
              ...current,
              [path]: {
                volume: { start_year: seriesYear },
                issue: {},
                metadata: Object.fromEntries(Object.entries(metadata).map(([field, value]) => [field, String(value)])),
                selectedFields: Object.keys(metadata),
              },
            }));
          }}
        /> : <div className="workspace-tool-empty"><Play size={28} /><strong>{selectedBulkCount === 0 ? "Select comics to run Auto Run" : selectedBulkCount > maxBulkComicItems ? "Too many comics selected" : "Auto Run could not be opened"}</strong><span>{selectedBulkCount === 0 ? "Choose files in the selection column, then return here." : selectedBulkCount > maxBulkComicItems ? `All bulk comic actions support up to ${maxBulkComicItems} comics at a time. Reduce the selection to continue.` : "The selected comics are within the limit. Try opening Auto Run again."}</span></div>}</div> : desktopSection === "bulk-edit" ? <div className="workspace-tool-content">{bulkEditOpen ? (
        <BulkMetadataEditor
          embedded
          files={results.filter((item) => item.ok && item.inspection && item.record && bulkSelection.has(item.path)).map((item) => ({
            id: item.record!.id,
            path: item.path,
          }))}
          onClose={() => { setBulkEditOpen(false); returnToEditWorkspace(); }}
          startRequest={workspaceStartRequest}
          onStartAvailabilityChange={setWorkspaceStartDisabled}
          onOperationBusyChange={handleWorkspaceOperationBusyChange}
          onApplyChanges={async (recordId, updates) => {
            const updatedRecord = applyComicEditById(recordId, { updates });
            const saved = await saveComicRecordById(recordId, updatedRecord);
            return {
              xmlAction: String(saved.payload.xml_action ?? "updated"),
              writeMethod: String(saved.payload.write_method ?? "Not reported"),
              writePriority: String(saved.payload.write_priority ?? "Not reported"),
            };
          }}
        />
      ) : <div className="workspace-tool-empty"><Pencil size={28} /><strong>{selectedBulkCount === 0 ? "Select comics to bulk edit" : selectedPendingMetadataCount > 0 ? "Save pending changes first" : "Bulk Edit could not be opened"}</strong><span>{selectedBulkCount === 0 ? "Choose one or more comics in the selection column, then return here." : selectedPendingMetadataCount > 0 ? "Bulk Edit is unavailable because one or more selected comics have unsaved metadata changes. Save or reject those changes first." : "Try opening Bulk Edit again."}</span></div>}</div> : desktopSection === "rename" ? <div className="workspace-tool-content">{renameOpen ? (
        <div className="workspace-rename-panel">
          <section className="detail-modal rename-modal workspace-embedded-modal" role="region" aria-labelledby="rename-title">
            <header className="modal-header"><div><p className="eyebrow" id="rename-title">BATCH COMIC RENAMER</p><p className="modal-subtitle">Preview new filenames before applying changes. Existing files will never be overwritten.</p></div><div className="rename-head-actions">
              <button type="button" className="icon-button" aria-label="Open filename formatter" aria-haspopup="dialog" aria-expanded={renameFormatEditorOpen} aria-controls="rename-format-editor" onClick={() => setRenameFormatEditorOpen(true)}><Menu size={19} /></button>
              <button type="button" className="icon-button" aria-label="Close rename preview" disabled={renameBusy} onClick={() => { setRenameFormatEditorOpen(false); setRenameOpen(false); returnToEditWorkspace(); }}><X size={19} /></button>
            </div></header>
            <div className="workspace-rename-content">
              <div className="modal-content">
                {renameError && <p className="error-message" role="alert">{renameError}</p>}
                {renderRenamePreviewRows()}
              </div>
              <footer className="modal-footer"><span>{renamePreview.length ? renamePreview.filter((item) => item.ok && !item.unchanged).length + " ready to rename, " + renamePreview.filter((item) => item.unchanged).length + " unchanged" : bulkSelection.size + " selected"}</span></footer>
            </div>
          </section>
          {renameFormatEditorOpen && (
            <div className="modal-backdrop rename-format-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setRenameFormatEditorOpen(false); }}>
              <section className="detail-modal rename-format-modal" role="dialog" aria-modal="true" aria-labelledby="rename-format-title">
                <header className="modal-header">
                  <div><p className="eyebrow">RENAME SETTINGS</p><h2 id="rename-format-title">Filename formatter</h2><p className="modal-subtitle">Customize the filename pattern and number padding.</p></div>
                  <button type="button" className="icon-button" aria-label="Close filename formatter" onClick={() => setRenameFormatEditorOpen(false)}><X size={19} /></button>
                </header>
                <div className="modal-content">
                  <div className="rename-format-editor" id="rename-format-editor">
                    <label className="metadata-editor-field">Format
                      <input ref={renameFormatInputRef} autoFocus maxLength={applicationContract.rename.format_max_length} value={renameJobFormat} onChange={(event) => { setRenameJobFormat(event.target.value); setRenamePreview([]); setRenameFilenameOverrides({}); }} />
                    </label>
                    <div className="rename-padding-grid">
                      <label className="metadata-editor-field">Issue number padding
                        <select value={renameJobIssuePadding} onChange={(event) => { setRenameJobIssuePadding(event.target.value); setRenamePreview([]); setRenameFilenameOverrides({}); }}>
                          {applicationContract.rename.padding_values.map((value) => <option key={value} value={String(value)}>{value === 0 ? "None" : `${value} digits`}</option>)}
                        </select>
                      </label>
                      <label className="metadata-editor-field">Volume number padding
                        <select value={renameJobVolumePadding} onChange={(event) => { setRenameJobVolumePadding(event.target.value); setRenamePreview([]); setRenameFilenameOverrides({}); }}>
                          {applicationContract.rename.padding_values.map((value) => <option key={value} value={String(value)}>{value === 0 ? "None" : `${value} digits`}</option>)}
                        </select>
                      </label>
                    </div>
                    <p className="muted">These settings apply only to this rename job. To change the default for future jobs, use Settings, then File renaming.</p>
                    <div className="rename-field-tokens" aria-label="Insert filename fields">
                      <span>Insert field:</span>
                      {(["series", "year", "volume", "issue", "title", "publisher"] as const).map((field) => (
                        <button key={field} type="button" className="rename-field-token" onClick={() => {
                          const input = renameFormatInputRef.current;
                          const start = input?.selectionStart ?? renameJobFormat.length;
                          const end = input?.selectionEnd ?? start;
                          const token = `{${field}}`;
                          const next = renameJobFormat.slice(0, start) + token + renameJobFormat.slice(end);
                          setRenameJobFormat(next);
                          setRenamePreview([]);
                          setRenameFilenameOverrides({});
                          window.requestAnimationFrame(() => {
                            if (!input) return;
                            input.focus();
                            const cursor = start + token.length;
                            input.setSelectionRange(cursor, cursor);
                          });
                        }}>{"{" + field + "}"}</button>
                      ))}
                    </div>
                    <p className="cache-location">Live example: <strong>{renameJobExample}</strong></p>
                    <p className="muted">The example uses the same formatting and filename-safety rules as an actual rename.</p>
                  </div>
                </div>
                <footer className="modal-footer"><span>Applies to this rename job only.</span><button type="button" className="secondary-button" onClick={() => setRenameFormatEditorOpen(false)}>Done</button></footer>
              </section>
            </div>
          )}
        </div>
      ) : <div className="workspace-tool-empty"><FileArchive size={28} /><strong>{selectedBulkCount === 0 ? "Select comics to rename" : selectedPendingMetadataCount > 0 ? "Save pending changes first" : "Rename could not be opened"}</strong><span>{selectedBulkCount === 0 ? "Choose one or more comics in the selection column, then return here." : selectedPendingMetadataCount > 0 ? "Rename uses saved metadata fields to build filenames. Save or reject the pending changes for the selected comics, then open Rename again." : "Try opening Rename again."}</span></div>}</div> : <div className="workspace-tool-content"><MoveWorkspace
          paths={selectedBulkPaths}
          pendingCount={selectedPendingMetadataCount}
          onClose={returnToEditWorkspace}
          onMoved={handleMovedComics}
          startRequest={workspaceStartRequest}
          refreshRequest={workspaceRefreshRequest}
          onStartAvailabilityChange={setWorkspaceStartDisabled}
          onRefreshAvailabilityChange={setWorkspaceRefreshDisabled}
          onOperationBusyChange={handleWorkspaceOperationBusyChange}
        /></div>}
          </section>
        </section>
        <nav ref={mobileWorkspaceNavRef}
          className={`mobile-bottom-nav${mobileNavActive === "edit" ? " edit-open" : " main-menu"}${editTagsMenuOpen ? " tags-open" : ""}`}
          style={!editTagsMenuOpen ? { gridTemplateColumns: `repeat(${(() => { const layout = getResponsiveWorkspaceMenu(workspaceMenuVisibleCount, activeWorkspaceMenuOptions); return layout.visible.length + (layout.overflow.length ? 1 : 0); })()}, minmax(0, 1fr))` } : undefined}
          aria-label="Mobile navigation">
          {renderContextualWorkspaceNavigation(true)}
        </nav>
      </section>



      {pickerMode && (
        <div className="modal-backdrop picker-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setPickerMode(null); }}>
          <section className="detail-modal picker-modal" role="dialog" aria-modal="true" aria-labelledby="picker-title">
            <header className="modal-header">
              <div><p className="eyebrow">MAPPED COMIC DIRECTORY</p><h2 id="picker-title">{pickerMode === "files" ? "Open files" : "Open directory"}</h2><p className="modal-subtitle">Browsing inside the mapped /comics directory. CBZ metadata saves overwrite in place.</p></div>
              <button type="button" className="icon-button" aria-label="Close file picker" onClick={(event) => { event.preventDefault(); event.stopPropagation(); setPickerMode(null); }}><X size={19} /></button>
            </header>
            <div className="picker-location"><button onClick={() => void browseTo(".", 0, true)}>Comics root</button><span>/</span><strong>{pickerPath === "." ? " " : pickerPath}</strong></div>
            <div className="picker-toolbar">
              <button className="secondary-button" onClick={() => pickerBrowse?.parent && void browseTo(pickerBrowse.parent)} disabled={!pickerBrowse?.parent || pickerLoading}><ChevronLeft size={15} /> Parent</button>
              <button className="secondary-button" onClick={() => void browseTo(pickerPath, 0, true)} disabled={pickerLoading}><RefreshCw size={14} /> Refresh</button>
            </div>
            {pickerError && <p className="error-message picker-error" role="alert">{pickerError}</p>}
            <div className="picker-list">
              {pickerLoading ? <p className="muted browser-message">Loading mapped directory...</p> : pickerBrowse?.entries.length ? pickerBrowse.entries.map((entry) => (
                <div className={"file-row" + (entry.kind === "file" && pickerMode === "files" ? " selectable-file-row" + (pickerSelection.includes(entry.path) ? " selected" : "") : "")} key={entry.path} onClick={entry.kind === "file" && pickerMode === "files" ? () => togglePickerFile(entry.path) : undefined} onDoubleClick={entry.kind === "file" && pickerMode === "files" ? (event) => { event.preventDefault(); event.stopPropagation(); setPickerMode(null); void inspectPaths([entry.path]); } : undefined}>
                  {entry.kind === "directory" ? (
                    <><Folder size={18} className="folder-icon" /><button className="entry-name folder-link" onClick={() => void browseTo(entry.path)}>{entry.name}</button><span className="entry-size">Folder</span></>
                  ) : pickerMode === "files" ? (
                    <><input type="checkbox" aria-label={"Select " + entry.name} checked={pickerSelection.includes(entry.path)} onClick={(event) => event.stopPropagation()} onChange={() => togglePickerFile(entry.path)} /><FileArchive size={18} className="file-icon" /><span className="entry-name">{entry.name}</span><span className="entry-size">{formatSize(entry.size_bytes)}</span></>
                  ) : <><span className="folder-spacer" /><FileArchive size={18} className="file-icon" /><span className="entry-name muted">{entry.name}</span></>}
                </div>
              )) : <p className="muted browser-message">No folders or supported comic files found here.</p>}
            </div>
            {pickerBrowse && (pickerOffset > 0 || pickerBrowse.has_more) && <div className="picker-toolbar">
              <span className="muted">Showing {pickerOffset + 1}-{pickerOffset + pickerBrowse.entries.length} of {pickerBrowse.total}</span>
              <button type="button" className="secondary-button" disabled={pickerOffset === 0 || pickerLoading} onClick={() => void browseTo(pickerPath, Math.max(0, pickerOffset - 200))}>Previous</button>
              <button type="button" className="secondary-button" disabled={!pickerBrowse.has_more || pickerLoading} onClick={() => void browseTo(pickerPath, pickerOffset + 200)}>Next</button>
            </div>}
            <footer className="modal-footer picker-footer">
              <span>{pickerMode === "files" ? pickerSelection.length + " file(s) selected" : "Current folder: " + (pickerPath === "." ? "Comics root" : pickerPath)}</span>
              {pickerMode === "files" ? (
                <button type="button" className="primary-button" disabled={!pickerSelection.length || inspecting} onClick={() => void inspectPaths(pickerSelection)}>{inspecting ? "Inspecting..." : "Open selected files"}</button>
              ) : (
                <div className="directory-open-actions">
                  <label className="directory-recursive-option">
                    <input type="checkbox" checked={recursiveFolderInspection} onChange={(event) => setRecursiveFolderInspection(event.target.checked)} disabled={pickerLoading || inspecting} />
                    Include subfolders (recursive)
                  </label>
                  <button type="button" className="primary-button" disabled={pickerLoading || inspecting} onClick={() => void inspectDirectory()}>{inspecting ? "Inspecting..." : "Open this directory"}</button>
                </div>
              )}
            </footer>
          </section>
        </div>
      )}

      {changeDiagnosticPath && changeDiagnosticItem?.record && changeDiagnostic && (
        <div
          className="modal-backdrop change-diagnostic-backdrop"
          role="presentation"
          onClick={(event) => { if (event.target === event.currentTarget) setChangeDiagnosticPath(null); }}
        >
          <section
            className="detail-modal change-diagnostic-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="change-diagnostic-title"
            onClick={(event) => event.stopPropagation()}
          >
            <header className="modal-header">
              <div>
                <h2 id="change-diagnostic-title">Why is this comic marked as changed?</h2>
                <p className="modal-subtitle">{changeDiagnosticItem.path.split("/").pop()}</p>
              </div>
              <button type="button" className="icon-button" aria-label="Close change diagnostics" onClick={() => setChangeDiagnosticPath(null)}><X size={19} /></button>
            </header>
            <div className="modal-content change-diagnostic-content">
              <p className="change-diagnostic-intro">
                The file-list highlight comes from comparing every stored metadata value, Series Year, and staged cover against the ComicRecord baseline. Tab dots use a narrower rule: only fields recognized by the Metadata Editor's editable-field groups, plus Pages, produce a tab indicator. The comparison below identifies which row-level differences do and do not map to a tab dot.
              </p>
              {changeDiagnostic.fields.length ? (
                <div className="change-diagnostic-list">
                  {changeDiagnostic.fields.map((change) => (
                    <article className="change-diagnostic-item" key={change.field}>
                      <div className="change-diagnostic-heading">
                        <strong>{change.label}</strong>
                        <span className={change.writtenToXml === true ? "change-diagnostic-xml yes" : change.writtenToXml === false ? "change-diagnostic-xml no" : "change-diagnostic-xml unknown"}>
                          {change.writtenToXml === true ? "Written to ComicInfo.xml" : change.writtenToXml === false ? "Not written to ComicInfo.xml" : "XML mapping unavailable"}
                        </span>
                      </div>
                      <div className="change-diagnostic-values">
                        <div><small>Comparison baseline</small><pre>{formatDiagnosticValue(change.originalValue)}</pre></div>
                        <div><small>Current value</small><pre>{formatDiagnosticValue(change.currentValue)}</pre></div>
                      </div>
                      <div className="change-diagnostic-meta">
                        <span>Source: {change.source}</span>
                        <span>XML element: {change.xmlTag ?? "None"}</span>
                        <span>{change.tabIndicator ? `Tab indicator: ${change.tabIndicator}` : "Tab indicator: none"}</span>
                      </div>
                      <p>{change.reason}</p>
                      {change.source === "Filename parsing" && <small className="change-diagnostic-note">The original XML value is not retained separately for this field in the current record.</small>}
                    </article>
                  ))}
                </div>
              ) : <p className="muted">No scalar or Page metadata differences were found.</p>}
              {changeDiagnostic.seriesYear && (
                <article className="change-diagnostic-item change-diagnostic-internal">
                  <div className="change-diagnostic-heading"><strong>Series Year</strong><span className="change-diagnostic-xml no">Internal matching data, not written to XML</span></div>
                  <div className="change-diagnostic-values">
                    <div><small>Comparison baseline</small><pre>{formatDiagnosticValue(changeDiagnostic.seriesYear.originalValue)}</pre></div>
                    <div><small>Current value</small><pre>{formatDiagnosticValue(changeDiagnostic.seriesYear.currentValue)}</pre></div>
                  </div>
                  <p>Series Year is retained for series/run identification and is not a ComicInfo.xml field. It is included in the row-level pending comparison but does not map to a Metadata Editor tab dot.</p>
                </article>
              )}
              {changeDiagnostic.replacementCover && (
                <article className="change-diagnostic-item change-diagnostic-internal">
                  <div className="change-diagnostic-heading"><strong>Replacement cover</strong><span className="change-diagnostic-xml no">Archive change, not XML metadata</span></div>
                  <p>A replacement cover image is staged for this comic. The current tab-dot logic does not include cover replacement, so it can make the file row green without lighting a tab.</p>
                </article>
              )}
              <p className="change-diagnostic-count">
                {changeDiagnostic.fields.length + Number(Boolean(changeDiagnostic.seriesYear)) + Number(changeDiagnostic.replacementCover)} difference(s) detected
              </p>
            </div>
            <footer className="modal-footer change-diagnostic-footer">
              <span>This diagnostic view does not modify or save the comic.</span>
              <div>
                <button type="button" className="secondary-button" onClick={() => {
                  setActiveResultPath(changeDiagnosticItem.path);
                  setSelectedResultsPage(Math.floor(results.indexOf(changeDiagnosticItem) / selectedResultsPageSize));
                  setChangeDiagnosticPath(null);
                }}>Open comic</button>
                <button type="button" className="primary-button" onClick={() => setChangeDiagnosticPath(null)}>Close</button>
              </div>
            </footer>
          </section>
        </div>
      )}

      {coverLightboxOpen && activeResult && (
        <div
          className="cover-lightbox-backdrop"
          role="presentation"
          onClick={(event) => { if (event.target === event.currentTarget) setCoverLightboxOpen(false); }}
        >
          <section
            className="cover-lightbox"
            role="dialog"
            aria-modal="true"
            aria-label="Expanded comic cover preview"
            onClick={(event) => { if (event.target === event.currentTarget) setCoverLightboxOpen(false); }}
          >
            <button type="button" className="icon-button cover-lightbox-close" aria-label="Close enlarged cover preview" onClick={() => setCoverLightboxOpen(false)}><X size={21} /></button>
            <img
              src={"/api/comics/cover-lightbox?path=" + encodeURIComponent(activeResult.path)}
              alt={"Enlarged cover preview for " + activeResult.path.split("/").pop()}
            />
          </section>
        </div>
      )}
    </main>
  );
}


export default function App() {
  return <ActivityProvider><AppContent /></ActivityProvider>;
}
