export type IdentifyStage = "series" | "issues" | "review";
export type ComicVineRateWait = { resource: string; wait_seconds: number } | null;

export interface IdentifyWorkspaceComponentProps {
  readonly activeResult: any | null;
  readonly coverPreviewRevision: number;
  readonly issueSearchNumber: string;
  readonly identifyBusy: boolean;
  readonly identifyError: string | null;
  readonly identifyLog: readonly string[];
  readonly identifyStage: IdentifyStage;
  readonly setIdentifyStage: (value: IdentifyStage) => void;
  readonly comicVineRateWait: ComicVineRateWait;
  readonly activityOpen: boolean;
  readonly setActivityOpen: (value: boolean | ((current: boolean) => boolean)) => void;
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

export function isIdentifyWorkspaceComponentProps(value: unknown): value is IdentifyWorkspaceComponentProps {
  if (!value || typeof value !== "object") return false;
  const p = value as Record<string, unknown>;
  return (p.activeResult === null || typeof p.activeResult === "object")
    && typeof p.coverPreviewRevision === "number"
    && typeof p.issueSearchNumber === "string"
    && typeof p.identifyBusy === "boolean"
    && (typeof p.identifyError === "string" || p.identifyError === null)
    && Array.isArray(p.identifyLog)
    && (p.identifyStage === "series" || p.identifyStage === "issues" || p.identifyStage === "review")
    && typeof p.setIdentifyStage === "function"
    && (p.comicVineRateWait === null || typeof p.comicVineRateWait === "object")
    && typeof p.activityOpen === "boolean"
    && typeof p.setActivityOpen === "function"
    && typeof p.seriesSearchQuery === "string"
    && typeof p.setSeriesSearchQuery === "function"
    && typeof p.rerunSeriesSearch === "function"
    && typeof p.seriesFilterOpen === "boolean"
    && typeof p.setSeriesFilterOpen === "function"
    && typeof p.seriesFilterQuery === "string"
    && typeof p.setSeriesFilterQuery === "function"
    && (p.resultLayout === "grid" || p.resultLayout === "list")
    && typeof p.setResultLayout === "function"
    && (p.previouslyTaggedCandidate === null || typeof p.previouslyTaggedCandidate === "object")
    && (p.selectedVolume === null || typeof p.selectedVolume === "object")
    && typeof p.loadIssuesForVolume === "function"
    && Array.isArray(p.filteredSeriesCandidates)
    && typeof p.normalizedSeriesFilterQuery === "string"
    && Array.isArray(p.seriesCandidates)
    && typeof p.collectedRangeHint === "boolean"
    && Array.isArray(p.issueCandidates)
    && (p.selectedIssue === null || typeof p.selectedIssue === "object")
    && typeof p.setSelectedIssue === "function"
    && typeof p.applyIdentifiedMatch === "function";
}
