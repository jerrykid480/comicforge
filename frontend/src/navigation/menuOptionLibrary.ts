import {
  Activity, ArrowRightLeft, ChevronLeft, Eraser, FileArchive, Home, MoreHorizontal,
  Pencil, Play, RefreshCw, Save, Settings, Sparkles, Tag, Trash2, Undo2,
  type LucideIcon,
} from "lucide-react";

export type MenuOptionId =
  | "home" | "edit" | "identify" | "tags" | "save" | "back"
  | "reject-changes" | "clear-all-tags" | "delete-xml"
  | "auto-run" | "bulk-edit" | "rename" | "move" | "start" | "refresh-preview"
  | "activity-center" | "settings" | "more";

export type MenuActionId =
  | "navigate-home" | "navigate-edit" | "start-identification"
  | "open-edit-tags-context" | "save-active-metadata" | "navigate-back"
  | "reject-active-metadata-changes" | "clear-active-comicinfo-tags"
  | "delete-active-comicinfo-xml" | "start-auto-run" | "open-bulk-edit"
  | "open-rename" | "open-move" | "start-active-workspace" | "refresh-active-preview"
  | "open-activity-center" | "open-settings" | "toggle-overflow-menu";

export type MenuOption = {
  id: MenuOptionId;
  label: string;
  icon: LucideIcon;
  actionId: MenuActionId;
  description: string;
  overflowEligible: boolean;
};

export const MENU_OPTION_LIBRARY: Readonly<Record<MenuOptionId, MenuOption>> = {
  home: { id: "home", label: "Home", icon: Home, actionId: "navigate-home", description: "Return to the initial file-selection view.", overflowEligible: true },
  edit: { id: "edit", label: "Edit", icon: Pencil, actionId: "navigate-edit", description: "Open the Edit workspace for the active inspected comic.", overflowEligible: true },
  identify: { id: "identify", label: "Identify", icon: Sparkles, actionId: "start-identification", description: "Start ComicVine identification for the active comic.", overflowEligible: true },
  tags: { id: "tags", label: "Tags", icon: Tag, actionId: "open-edit-tags-context", description: "Open the nested Tags menu within Edit.", overflowEligible: true },
  save: { id: "save", label: "Save", icon: Save, actionId: "save-active-metadata", description: "Save pending metadata for the active comic.", overflowEligible: true },
  back: { id: "back", label: "Back", icon: ChevronLeft, actionId: "navigate-back", description: "Return to the previously active menu or navigation context.", overflowEligible: true },
  "reject-changes": { id: "reject-changes", label: "Reject Changes", icon: Undo2, actionId: "reject-active-metadata-changes", description: "Reject pending metadata changes.", overflowEligible: true },
  "clear-all-tags": { id: "clear-all-tags", label: "Clear All Tags", icon: Eraser, actionId: "clear-active-comicinfo-tags", description: "Clear all tags in the active ComicInfo.xml.", overflowEligible: true },
  "delete-xml": { id: "delete-xml", label: "Delete XML", icon: Trash2, actionId: "delete-active-comicinfo-xml", description: "Delete the active ComicInfo.xml through the guarded operation.", overflowEligible: true },
  "auto-run": { id: "auto-run", label: "Auto Run", icon: Play, actionId: "start-auto-run", description: "Open Auto Run for selected comic files.", overflowEligible: true },
  "bulk-edit": { id: "bulk-edit", label: "Bulk Edit", icon: Pencil, actionId: "open-bulk-edit", description: "Open Bulk Edit for selected comics.", overflowEligible: true },
  rename: { id: "rename", label: "Rename", icon: FileArchive, actionId: "open-rename", description: "Open Rename for selected comics.", overflowEligible: true },
  move: { id: "move", label: "Move", icon: ArrowRightLeft, actionId: "open-move", description: "Open Move for selected comics.", overflowEligible: true },
  start: { id: "start", label: "Start", icon: Play, actionId: "start-active-workspace", description: "Start the operation configured in the active workspace.", overflowEligible: true },
  "refresh-preview": { id: "refresh-preview", label: "Refresh Preview", icon: RefreshCw, actionId: "refresh-active-preview", description: "Refresh the preview in the active workspace.", overflowEligible: true },
  "activity-center": { id: "activity-center", label: "Activity Center", icon: Activity, actionId: "open-activity-center", description: "Open the Activity Center header control.", overflowEligible: false },
  settings: { id: "settings", label: "Settings", icon: Settings, actionId: "open-settings", description: "Open the Settings header control.", overflowEligible: false },
  more: { id: "more", label: "More", icon: MoreHorizontal, actionId: "toggle-overflow-menu", description: "Open the responsive overflow menu containing options that do not fit in the visible navigation.", overflowEligible: false },
};

export const MORE_MENU_MARKER = Object.freeze({ kind: "more-marker" as const });
export type MenuEntry = MenuOption | typeof MORE_MENU_MARKER;

export const MAIN_WORKSPACE_MENU_OPTIONS = [
  MENU_OPTION_LIBRARY.edit,
  MENU_OPTION_LIBRARY["auto-run"],
  MENU_OPTION_LIBRARY["bulk-edit"],
  MENU_OPTION_LIBRARY.rename,
  MENU_OPTION_LIBRARY.move,
] as const;

export const EDIT_WORKSPACE_MENU_OPTIONS = [
  MENU_OPTION_LIBRARY.identify, MENU_OPTION_LIBRARY.tags, MENU_OPTION_LIBRARY.save,
  MENU_OPTION_LIBRARY["auto-run"], MENU_OPTION_LIBRARY["bulk-edit"],
  MENU_OPTION_LIBRARY.rename, MENU_OPTION_LIBRARY.move,
] as const;

export const AUTO_RUN_WORKSPACE_MENU_OPTIONS = [
  MENU_OPTION_LIBRARY.start, MENU_OPTION_LIBRARY.edit, MORE_MENU_MARKER, MENU_OPTION_LIBRARY["bulk-edit"],
  MENU_OPTION_LIBRARY.rename, MENU_OPTION_LIBRARY.move,
] as const;

export const BULK_EDIT_WORKSPACE_MENU_OPTIONS = [
  MENU_OPTION_LIBRARY.start, MENU_OPTION_LIBRARY.edit, MORE_MENU_MARKER, MENU_OPTION_LIBRARY["auto-run"],
  MENU_OPTION_LIBRARY.rename, MENU_OPTION_LIBRARY.move,
] as const;

export const RENAME_WORKSPACE_MENU_OPTIONS = [
  MENU_OPTION_LIBRARY.start, MENU_OPTION_LIBRARY["refresh-preview"], MENU_OPTION_LIBRARY.edit, MORE_MENU_MARKER,
  MENU_OPTION_LIBRARY["auto-run"], MENU_OPTION_LIBRARY["bulk-edit"], MENU_OPTION_LIBRARY.move,
] as const;

export const MOVE_WORKSPACE_MENU_OPTIONS = [
  MENU_OPTION_LIBRARY.start, MENU_OPTION_LIBRARY["refresh-preview"], MENU_OPTION_LIBRARY.edit, MORE_MENU_MARKER,
  MENU_OPTION_LIBRARY["auto-run"], MENU_OPTION_LIBRARY["bulk-edit"], MENU_OPTION_LIBRARY.rename,
] as const;

export function getResponsiveWorkspaceMenu(visibleCount: number, entries: readonly MenuEntry[] = MAIN_WORKSPACE_MENU_OPTIONS) {
  const markerIndex = entries.indexOf(MORE_MENU_MARKER);
  const hasExplicitBoundary = markerIndex >= 0;
  const primaryOptions = (hasExplicitBoundary ? entries.slice(0, markerIndex) : entries) as readonly MenuOption[];
  const reservedOverflow = (hasExplicitBoundary ? entries.slice(markerIndex + 1) : []) as readonly MenuOption[];
  const count = Math.max(1, Math.min(primaryOptions.length, Math.floor(visibleCount)));
  const visible = primaryOptions.slice(0, count);
  const responsiveOverflow = primaryOptions.slice(count).filter((option) => option.overflowEligible);
  const overflow = [...responsiveOverflow, ...reservedOverflow.filter((option) => option.overflowEligible)];
  return { visible, overflow };
}

export const MORE_MENU_PRESENTATION = MENU_OPTION_LIBRARY.more;
