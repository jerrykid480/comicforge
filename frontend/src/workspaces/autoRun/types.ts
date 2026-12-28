export type AutoRunJobItem = {
  id: number;
  path: string;
  status: string;
  error?: string | null;
  result?: {
    activity?: string[];
    inspection?: any;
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
