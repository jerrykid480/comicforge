import {
  createWorkspaceComponentRegistry,
  defineWorkspaceComponent,
} from "../workspaceComponentRegistry";
import { EditWorkspaceDisplay } from "./components/EditWorkspaceDisplay";
import { isEditWorkspaceDisplayProps } from "./types";

export const EDIT_COMPONENT_REGISTRY = createWorkspaceComponentRegistry([
  defineWorkspaceComponent({
    id: "edit-metadata",
    label: "Edit metadata",
    component: EditWorkspaceDisplay,
    isProps: isEditWorkspaceDisplayProps,
  }),
]);
