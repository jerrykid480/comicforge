import type { BulkMetadataEditorProps } from "../../BulkMetadataEditor";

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
