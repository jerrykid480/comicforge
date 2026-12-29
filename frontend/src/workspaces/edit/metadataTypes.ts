import type { ReactNode } from "react";
import type { ComicInspection as Inspection, ComicMetadata } from "../../shared/comicTypes";

export type ComicPage = {
  image: number;
  type?: string;
  double_page?: boolean | null;
  bookmark?: string;
  key?: string;
  image_size?: number;
  image_width?: number;
  image_height?: number;
};

export type PendingMetadataDraft = {
  draft: Record<string, string>;
  pages: ComicPage[];
  pagesTouched: boolean;
  updates: Record<string, unknown>;
  seriesYear: string | null;
  coverReplacementPending?: boolean;
  replacementCover?: File | null;
};

export type EditMetadataFieldsProps = {
  path: string;
  productName: string;
  archiveType: string;
  metadata: ComicMetadata;
  metadataSource: string | null;
  filenameDerivedFields?: string[];
  pageNames: string[];
  coverEntry?: string | null;
  proposedMetadata?: Record<string, string> | null;
  selectedProposalFields?: string[] | null;
  onProposalSelectionChange?: (fields: string[]) => void;
  seriesYear?: string | null;
  pendingDraft?: PendingMetadataDraft | null;
  saveRequest?: number;
  tagsActionRequest?: { id: number; action: "clear" | "delete" | "reject" } | null;
  issueTitleSearchControl?: ReactNode;
  onDraftChange?: (draft: PendingMetadataDraft | null) => void;
  onSaved: (inspection: Inspection, savedPath?: string, coverReplaced?: boolean) => void | Promise<void>;
  onOperationBusyChange?: (operationId: string, busy: boolean) => void;
};
