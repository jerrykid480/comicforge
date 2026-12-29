import BulkMetadataEditor from "../../BulkMetadataEditor";
import { createWorkspaceComponentRegistry, defineWorkspaceComponent } from "../workspaceComponentRegistry";
import { isBulkEditorDisplayProps } from "./types";

export const BULK_EDIT_COMPONENT_REGISTRY = createWorkspaceComponentRegistry([
  defineWorkspaceComponent({
    id: "bulk-editor",
    label: "Bulk Metadata Editor",
    component: BulkMetadataEditor,
    isProps: isBulkEditorDisplayProps,
  }),
]);
