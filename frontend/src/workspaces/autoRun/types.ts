import type { ComicInspection } from "../../shared/comicTypes";

export type AutoRunJobItem = {
  id: number;
  path: string;
  status: string;
  error?: string | null;
  result?: {
    activity?: string[];
    inspection?: ComicInspection;
    path?: string;
    outcome?: string;
  } | null;
};

export interface AutoRunResultCounts {
  saved: number;
  changes: number;
  unchanged: number;
  unmatched: number;
  failed: number;
}
