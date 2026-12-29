export type IdentifyStage = "series" | "issues" | "review";
export type ComicVineRateWait = { resource: string; wait_seconds: number } | null;

export interface IdentifyCurrentComicDisplayProps {
  readonly activeResult: any | null;
  readonly coverPreviewRevision: number;
  readonly issueSearchNumber: string;
  readonly seriesSearchQuery: string;
  readonly identifyBusy: boolean;
  readonly identifyError: string | null;
}

export interface IdentifyActivityDisplayProps {
  readonly comicVineRateWait: ComicVineRateWait;
  readonly identifyBusy: boolean;
  readonly identifyError: string | null;
  readonly identifyLog: readonly string[];
  readonly activityOpen: boolean;
  readonly setActivityOpen: (value: boolean | ((current: boolean) => boolean)) => void;
}

export interface IdentifyThreeStageReviewProps {
  readonly activeResult: any | null;
  readonly coverPreviewRevision: number;
  readonly identifyBusy: boolean;
  readonly identifyStage: IdentifyStage;
  readonly setIdentifyStage: (value: IdentifyStage) => void;
  readonly seriesSearchQuery: string;
  readonly setSeriesSearchQuery: (value: string) => void;
  readonly rerunSeriesSearch: () => Promise<void>;
  readonly seriesFilterOpen: boolean;
  readonly setSeriesFilterOpen: (value: boolean) => void;
  readonly seriesFilterQuery: string;
  readonly setSeriesFilterQuery: (value: string) => void;
  readonly resultLayout: "grid" | "list";
  readonly setResultLayout: (value: "grid" | "list") => void;
  readonly previouslyTaggedCandidate: any | null;
  readonly selectedVolume: any | null;
  readonly loadIssuesForVolume: (volume: any) => Promise<void>;
  readonly filteredSeriesCandidates: any[];
  readonly normalizedSeriesFilterQuery: string;
  readonly seriesCandidates: any[];
  readonly collectedRangeHint: boolean;
  readonly issueCandidates: any[];
  readonly selectedIssue: any | null;
  readonly setSelectedIssue: (value: any | null) => void;
  readonly applyIdentifiedMatch: () => Promise<void>;
}

function isObjectOrNull(value: unknown): boolean {
  return value === null || typeof value === "object";
}

export function isIdentifyCurrentComicDisplayProps(value: unknown): value is IdentifyCurrentComicDisplayProps {
  if (!value || typeof value !== "object") return false;
  const p = value as Record<string, unknown>;
  return isObjectOrNull(p.activeResult)
    && typeof p.coverPreviewRevision === "number"
    && typeof p.issueSearchNumber === "string"
    && typeof p.seriesSearchQuery === "string"
    && typeof p.identifyBusy === "boolean"
    && (typeof p.identifyError === "string" || p.identifyError === null);
}

export function isIdentifyActivityDisplayProps(value: unknown): value is IdentifyActivityDisplayProps {
  if (!value || typeof value !== "object") return false;
  const p = value as Record<string, unknown>;
  return (p.comicVineRateWait === null || typeof p.comicVineRateWait === "object")
    && typeof p.identifyBusy === "boolean"
    && (typeof p.identifyError === "string" || p.identifyError === null)
    && Array.isArray(p.identifyLog)
    && typeof p.activityOpen === "boolean"
    && typeof p.setActivityOpen === "function";
}

export function isIdentifyThreeStageReviewProps(value: unknown): value is IdentifyThreeStageReviewProps {
  if (!value || typeof value !== "object") return false;
  const p = value as Record<string, unknown>;
  return isObjectOrNull(p.activeResult)
    && typeof p.coverPreviewRevision === "number"
    && typeof p.identifyBusy === "boolean"
    && (p.identifyStage === "series" || p.identifyStage === "issues" || p.identifyStage === "review")
    && typeof p.setIdentifyStage === "function"
    && typeof p.seriesSearchQuery === "string"
    && typeof p.setSeriesSearchQuery === "function"
    && typeof p.rerunSeriesSearch === "function"
    && typeof p.seriesFilterOpen === "boolean"
    && typeof p.setSeriesFilterOpen === "function"
    && typeof p.seriesFilterQuery === "string"
    && typeof p.setSeriesFilterQuery === "function"
    && (p.resultLayout === "grid" || p.resultLayout === "list")
    && typeof p.setResultLayout === "function"
    && isObjectOrNull(p.previouslyTaggedCandidate)
    && isObjectOrNull(p.selectedVolume)
    && typeof p.loadIssuesForVolume === "function"
    && Array.isArray(p.filteredSeriesCandidates)
    && typeof p.normalizedSeriesFilterQuery === "string"
    && Array.isArray(p.seriesCandidates)
    && typeof p.collectedRangeHint === "boolean"
    && Array.isArray(p.issueCandidates)
    && isObjectOrNull(p.selectedIssue)
    && typeof p.setSelectedIssue === "function"
    && typeof p.applyIdentifiedMatch === "function";
}
