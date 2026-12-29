import {
  createWorkspaceComponentRegistry,
  defineWorkspaceComponent,
} from "../workspaceComponentRegistry";
import { EditMetadataDisplay } from "./components/EditMetadataDisplay";
import { isEditMetadataDisplayProps } from "./types";

export const EDIT_COMPONENT_REGISTRY = createWorkspaceComponentRegistry([
  defineWorkspaceComponent({
    id: "edit-metadata",
    label: "Edit metadata",
    component: EditMetadataDisplay,
    isProps: isEditMetadataDisplayProps,
  }),
]);
