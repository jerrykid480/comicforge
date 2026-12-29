export type BrowseEntry = { name: string; path: string; kind: "directory" | "file"; size_bytes?: number };
export type BrowseResult = {
  path: string;
  parent: string | null;
  session_id: string;
  entries: BrowseEntry[];
  offset: number;
  limit: number;
  total: number;
  has_more: boolean;
};
export type MoveRow = {
  path: string;
  old_name: string;
  series: string | null;
  remembered_destination: string | null;
  destination: string | null;
  new_path: string | null;
  ok: boolean;
  unchanged: boolean;
  error: string | null;
};
export type MovedPath = { old_path: string; path: string };
export type CompletedMoveRow = { path: string; old_name: string; series: string | null; destination: string | null; new_path: string | null };

export type MoveWorkspaceProps = {
  paths: string[];
  pendingCount: number;
  onClose: () => void;
  onMoved: (moved: MovedPath[], unchanged: string[]) => void | Promise<void>;
  onOperationBusyChange?: (operationId: string, busy: boolean) => void;
  startRequest?: number;
  refreshRequest?: number;
  onStartAvailabilityChange?: (disabled: boolean) => void;
  onRefreshAvailabilityChange?: (disabled: boolean) => void;
  modal?: boolean;
};

export function isMoveWorkspaceProps(value: unknown): value is MoveWorkspaceProps {
  if (!value || typeof value !== "object") return false;
  const p = value as Record<string, unknown>;
  return Array.isArray(p.paths) && p.paths.every((path) => typeof path === "string")
    && typeof p.pendingCount === "number"
    && typeof p.onClose === "function"
    && typeof p.onMoved === "function"
    && (p.onOperationBusyChange === undefined || typeof p.onOperationBusyChange === "function")
    && (p.startRequest === undefined || typeof p.startRequest === "number")
    && (p.refreshRequest === undefined || typeof p.refreshRequest === "number")
    && (p.onStartAvailabilityChange === undefined || typeof p.onStartAvailabilityChange === "function")
    && (p.onRefreshAvailabilityChange === undefined || typeof p.onRefreshAvailabilityChange === "function")
    && (p.modal === undefined || typeof p.modal === "boolean");
}

export interface MoveDestinationsDisplayProps {
  readonly paths: readonly string[];
  readonly pendingCount: number;
  readonly rows: readonly MoveRow[];
  readonly completedRows: readonly CompletedMoveRow[];
  readonly previewBusy: boolean;
  readonly moveBusy: boolean;
  readonly error: string | null;
  readonly readyCount: number;
  readonly unchangedCount: number;
  readonly confirmMove: boolean;
  readonly pickerForPath: string | null;
  readonly browsePath: string;
  readonly browseResult: BrowseResult | null;
  readonly browseOffset: number;
  readonly browseBusy: boolean;
  readonly browseError: string | null;
  readonly applyToMatchingSeries: boolean;
  readonly matchingSeriesCount: number;
  readonly selectedSeries: string | null;
  readonly modal: boolean;
  readonly onClose: () => void;
  readonly onOpenFolderPicker: (path: string) => void;
  readonly onConfirmMove: () => void;
  readonly onRefreshPreview: () => void;
  readonly onCancelMove: () => void;
  readonly onApplyMove: () => void;
  readonly onClosePicker: () => void;
  readonly onBrowseTo: (path: string, offset?: number) => void;
  readonly onChooseCurrentFolder: () => void;
  readonly onApplyToMatchingSeriesChange: (checked: boolean) => void;
}
