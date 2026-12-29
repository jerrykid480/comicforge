import {
  createWorkspaceComponentRegistry,
  defineWorkspaceComponent,
} from "../workspaceComponentRegistry";
import ActivityDisplay, { isActivityDisplayProps } from "./components/ActivityDisplay";
import CurrentComicDisplay, { isCurrentComicDisplayProps } from "./components/CurrentComicDisplay";
import IdentificationStagesDisplay, {
  isIdentificationStagesDisplayProps,
} from "./components/IdentificationStagesDisplay";

export const AUTO_RUN_COMPONENT_REGISTRY = createWorkspaceComponentRegistry([
  defineWorkspaceComponent({
    id: "current-comic",
    label: "Current Comic",
    component: CurrentComicDisplay,
    isProps: isCurrentComicDisplayProps,
  }),
  defineWorkspaceComponent({
    id: "identification-stages",
    label: "Identification Stages",
    component: IdentificationStagesDisplay,
    isProps: isIdentificationStagesDisplayProps,
  }),
  defineWorkspaceComponent({
    id: "activity",
    label: "Activity",
    component: ActivityDisplay,
    isProps: isActivityDisplayProps,
  }),
]);
