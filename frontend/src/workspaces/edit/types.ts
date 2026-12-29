import type { MetadataEditorProps } from "../../MetadataEditor";
import type { ComicInspection } from "../../shared/comicTypes";

export type EditMetadataEditorProps = Omit<
  MetadataEditorProps,
  "path" | "archiveType" | "metadata" | "metadataSource" | "filenameDerivedFields" | "pageNames" | "coverEntry"
>;

export interface EditMetadataDisplayProps {
  readonly activeResult: {
    readonly path: string;
    readonly inspection: ComicInspection;
  };
  readonly coverPreviewRevision: number;
  readonly pageNames: readonly string[];
  readonly loadedCoverPath: string | null;
  readonly failedCoverPath: string | null;
  readonly formatSize: (bytes: number) => string;
  readonly onOpenCover: () => void;
  readonly onCoverLoad: () => void;
  readonly onCoverError: () => void;
  readonly metadataEditorProps: EditMetadataEditorProps;
}

export function isEditMetadataDisplayProps(value: unknown): value is EditMetadataDisplayProps {
  if (!value || typeof value !== "object") return false;
  const p = value as Record<string, unknown>;
  const result = p.activeResult;
  const editor = p.metadataEditorProps;
  return Boolean(result)
    && typeof result === "object"
    && typeof (result as Record<string, unknown>).path === "string"
    && Boolean((result as Record<string, unknown>).inspection)
    && typeof (result as Record<string, unknown>).inspection === "object"
    && typeof p.coverPreviewRevision === "number"
    && Array.isArray(p.pageNames)
    && p.pageNames.every((name) => typeof name === "string")
    && (typeof p.loadedCoverPath === "string" || p.loadedCoverPath === null)
    && (typeof p.failedCoverPath === "string" || p.failedCoverPath === null)
    && typeof p.formatSize === "function"
    && typeof p.onOpenCover === "function"
    && typeof p.onCoverLoad === "function"
    && typeof p.onCoverError === "function"
    && Boolean(editor)
    && typeof editor === "object"
    && typeof (editor as Record<string, unknown>).productName === "string"
    && typeof (editor as Record<string, unknown>).onSaved === "function";
}
