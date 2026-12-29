import MoveWorkspace from "../../MoveWorkspace";
import { createWorkspaceComponentRegistry, defineWorkspaceComponent } from "../workspaceComponentRegistry";
import { isMoveWorkspaceProps } from "./types";

export const MOVE_COMPONENT_REGISTRY = createWorkspaceComponentRegistry([
  defineWorkspaceComponent({
    id: "move-destinations",
    label: "Move Destinations",
    component: MoveWorkspace,
    isProps: isMoveWorkspaceProps,
  }),
]);
