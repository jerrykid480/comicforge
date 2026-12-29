import RenamePreviewDisplay from "./components/RenamePreviewDisplay";
import { createWorkspaceComponentRegistry, defineWorkspaceComponent } from "../workspaceComponentRegistry";
import { isRenamePreviewDisplayProps } from "./types";

export const RENAME_COMPONENT_REGISTRY = createWorkspaceComponentRegistry([
  defineWorkspaceComponent({
    id: "rename-preview",
    label: "Rename Preview",
    component: RenamePreviewDisplay,
    isProps: isRenamePreviewDisplayProps,
  }),
]);
