import {
  Activity, ArrowRightLeft, ChevronLeft, Eraser, FileArchive,
  Pencil, Play, RefreshCw, Save, Settings, Sparkles, Tag, Trash2, Undo2,
  type LucideIcon,
} from "lucide-react";

export type MenuOptionId =
  | "edit" | "identify" | "tags" | "save" | "back"
  | "reject-changes" | "clear-all-tags" | "delete-xml"
  | "auto-run" | "bulk-edit" | "rename" | "move" | "start" | "refresh-preview"
  | "activity-center" | "settings";

export type MenuActionId =
  | "navigate-edit" | "start-identification"
  | "open-edit-tags-context" | "save-active-metadata" | "navigate-back"
  | "reject-active-metadata-changes" | "clear-active-comicinfo-tags"
  | "delete-active-comicinfo-xml" | "start-auto-run" | "open-bulk-edit"
  | "open-rename" | "open-move" | "start-active-workspace" | "refresh-active-preview"
  | "open-activity-center" | "open-settings";

export type MenuOption = {
  id: MenuOptionId;
  label: string;
  icon: LucideIcon;
  actionId: MenuActionId;
  description: string;
};

export const MENU_OPTION_LIBRARY: Readonly<Record<MenuOptionId, MenuOption>> = {
  edit: { id: "edit", label: "Edit", icon: Pencil, actionId: "navigate-edit", description: "Open the Edit workspace for the active inspected comic." },
  identify: { id: "identify", label: "Identify", icon: Sparkles, actionId: "start-identification", description: "Start ComicVine identification for the active comic." },
  tags: { id: "tags", label: "Tags", icon: Tag, actionId: "open-edit-tags-context", description: "Open the nested Tags menu within Edit." },
  save: { id: "save", label: "Save", icon: Save, actionId: "save-active-metadata", description: "Save pending metadata for the active comic." },
  back: { id: "back", label: "Back", icon: ChevronLeft, actionId: "navigate-back", description: "Return to the previously active menu or navigation context." },
  "reject-changes": { id: "reject-changes", label: "Reject Changes", icon: Undo2, actionId: "reject-active-metadata-changes", description: "Reject pending metadata changes." },
  "clear-all-tags": { id: "clear-all-tags", label: "Clear All Tags", icon: Eraser, actionId: "clear-active-comicinfo-tags", description: "Clear all tags in the active ComicInfo.xml." },
  "delete-xml": { id: "delete-xml", label: "Delete XML", icon: Trash2, actionId: "delete-active-comicinfo-xml", description: "Delete the active ComicInfo.xml through the guarded operation." },
  "auto-run": { id: "auto-run", label: "Auto Run", icon: Play, actionId: "start-auto-run", description: "Open Auto Run for selected comic files." },
  "bulk-edit": { id: "bulk-edit", label: "Bulk Edit", icon: Pencil, actionId: "open-bulk-edit", description: "Open Bulk Edit for selected comics." },
  rename: { id: "rename", label: "Rename", icon: FileArchive, actionId: "open-rename", description: "Open Rename for selected comics." },
  move: { id: "move", label: "Move", icon: ArrowRightLeft, actionId: "open-move", description: "Open Move for selected comics." },
  start: { id: "start", label: "Start", icon: Play, actionId: "start-active-workspace", description: "Start the operation configured in the active workspace." },
  "refresh-preview": { id: "refresh-preview", label: "Refresh Preview", icon: RefreshCw, actionId: "refresh-active-preview", description: "Refresh the preview in the active workspace." },
  "activity-center": { id: "activity-center", label: "Activity Center", icon: Activity, actionId: "open-activity-center", description: "Open the Activity Center header control." },
  settings: { id: "settings", label: "Settings", icon: Settings, actionId: "open-settings", description: "Open application settings." },
};

export const MAIN_WORKSPACE_MENU_OPTIONS = [
  MENU_OPTION_LIBRARY.edit,
  MENU_OPTION_LIBRARY["auto-run"],
  MENU_OPTION_LIBRARY["bulk-edit"],
  MENU_OPTION_LIBRARY.rename,
  MENU_OPTION_LIBRARY.move,
] as const;

export const EDIT_WORKSPACE_MENU_OPTIONS = [
  MENU_OPTION_LIBRARY.identify,
  MENU_OPTION_LIBRARY.tags,
  MENU_OPTION_LIBRARY.save,
] as const;

export const AUTO_RUN_WORKSPACE_MENU_OPTIONS = [
  MENU_OPTION_LIBRARY.start,
] as const;

export const BULK_EDIT_WORKSPACE_MENU_OPTIONS = [
  MENU_OPTION_LIBRARY.start,
] as const;

export const RENAME_WORKSPACE_MENU_OPTIONS = [
  MENU_OPTION_LIBRARY.start,
  MENU_OPTION_LIBRARY["refresh-preview"],
] as const;

export const MOVE_WORKSPACE_MENU_OPTIONS = [
  MENU_OPTION_LIBRARY.start,
  MENU_OPTION_LIBRARY["refresh-preview"],
] as const;
