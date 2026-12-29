import type { RefObject } from "react";

export type RenamePreviewItem = {
  path: string;
  old_name?: string;
  new_name?: string | null;
  ok: boolean;
  unchanged?: boolean;
  error?: string | null;
};

export type RenameSettingsStatus = "loading" | "saving" | "saved" | "error";

export interface RenamePreviewDisplayProps {
  readonly format: string;
  readonly issuePadding: string;
  readonly volumePadding: string;
  readonly settingsStatus: RenameSettingsStatus;
  readonly example: string;
  readonly error: string | null;
  readonly preview: readonly RenamePreviewItem[];
  readonly filenameOverrides: Readonly<Record<string, string>>;
  readonly busy: boolean;
  readonly selectedCount: number;
  readonly formatEditorOpen: boolean;
  readonly formatInputRef: RefObject<HTMLInputElement | null>;
  readonly setFormatEditorOpen: (value: boolean | ((current: boolean) => boolean)) => void;
  readonly onFormatChange: (value: string) => void;
  readonly onIssuePaddingChange: (value: string) => void;
  readonly onVolumePaddingChange: (value: string) => void;
  readonly onFilenameChange: (path: string, value: string, extension: string) => void;
  readonly onClose: () => void;
}

export function isRenamePreviewDisplayProps(value: unknown): value is RenamePreviewDisplayProps {
  if (!value || typeof value !== "object") return false;
  const p = value as Record<string, unknown>;
  const previewValid = Array.isArray(p.preview) && p.preview.every((item) => {
    if (!item || typeof item !== "object") return false;
    const row = item as Record<string, unknown>;
    return typeof row.path === "string"
      && typeof row.ok === "boolean"
      && (row.old_name === undefined || typeof row.old_name === "string")
      && (row.new_name === undefined || row.new_name === null || typeof row.new_name === "string")
      && (row.unchanged === undefined || typeof row.unchanged === "boolean")
      && (row.error === undefined || row.error === null || typeof row.error === "string");
  });
  return typeof p.format === "string"
    && typeof p.issuePadding === "string"
    && typeof p.volumePadding === "string"
    && ["loading", "saving", "saved", "error"].includes(String(p.settingsStatus))
    && typeof p.example === "string"
    && (typeof p.error === "string" || p.error === null)
    && previewValid
    && Boolean(p.filenameOverrides) && typeof p.filenameOverrides === "object" && !Array.isArray(p.filenameOverrides)
    && typeof p.busy === "boolean"
    && typeof p.selectedCount === "number"
    && typeof p.formatEditorOpen === "boolean"
    && Boolean(p.formatInputRef) && typeof p.formatInputRef === "object"
    && typeof p.setFormatEditorOpen === "function"
    && typeof p.onFormatChange === "function"
    && typeof p.onIssuePaddingChange === "function"
    && typeof p.onVolumePaddingChange === "function"
    && typeof p.onFilenameChange === "function"
    && typeof p.onClose === "function";
}
