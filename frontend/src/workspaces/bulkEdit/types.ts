import type { ComicInspection as Inspection } from "../../shared/comicTypes";

export type BulkFile = { path: string; archiveType: string };

export interface BulkMetadataEditorProps {
  files: BulkFile[];
  embedded?: boolean;
  onClose: () => void;
  onSaved: (originalPath: string, inspection: Inspection, savedPath?: string) => void | Promise<void>;
  onOperationBusyChange?: (operationId: string, busy: boolean) => void;
  startRequest?: number;
  onStartAvailabilityChange?: (disabled: boolean) => void;
}

export function isBulkEditorDisplayProps(value: unknown): value is BulkMetadataEditorProps {
  if (!value || typeof value !== "object") return false;
  const props = value as Record<string, unknown>;
  return Array.isArray(props.files)
    && props.files.every((file) => Boolean(file)
      && typeof file === "object"
      && typeof (file as Record<string, unknown>).path === "string"
      && typeof (file as Record<string, unknown>).archiveType === "string")
    && typeof props.onClose === "function"
    && typeof props.onSaved === "function"
    && (props.embedded === undefined || typeof props.embedded === "boolean")
    && (props.startRequest === undefined || typeof props.startRequest === "number")
    && (props.onOperationBusyChange === undefined || typeof props.onOperationBusyChange === "function")
    && (props.onStartAvailabilityChange === undefined || typeof props.onStartAvailabilityChange === "function");
}
