import { createWorkspaceComponentRegistry, defineWorkspaceComponent } from "../workspaceComponentRegistry";
import IdentifyActivityDisplay from "./components/IdentifyActivityDisplay";
import IdentifyCurrentComicDisplay from "./components/IdentifyCurrentComicDisplay";
import IdentifyThreeStageReview from "./components/IdentifyThreeStageReview";
import { isIdentifyActivityDisplayProps, isIdentifyCurrentComicDisplayProps, isIdentifyThreeStageReviewProps } from "./types";

export const IDENTIFY_COMPONENT_REGISTRY = createWorkspaceComponentRegistry([
  defineWorkspaceComponent({
    id: "identify-current-comic",
    label: "Current Comic",
    component: IdentifyCurrentComicDisplay,
    isProps: isIdentifyCurrentComicDisplayProps,
  }),
  defineWorkspaceComponent({
    id: "identify-activity",
    label: "Activity",
    component: IdentifyActivityDisplay,
    isProps: isIdentifyActivityDisplayProps,
  }),
  defineWorkspaceComponent({
    id: "identify-three-stage-review",
    label: "Three-Stage Review",
    component: IdentifyThreeStageReview,
    isProps: isIdentifyThreeStageReviewProps,
  }),
]);
