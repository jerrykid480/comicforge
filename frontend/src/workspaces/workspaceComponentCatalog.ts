import { createWorkspaceComponentRegistry, defineWorkspaceComponent } from "./workspaceComponentRegistry";
import ActivityDisplay, { isActivityDisplayProps } from "./autoRun/components/ActivityDisplay";
import CurrentComicDisplay, { isCurrentComicDisplayProps } from "./autoRun/components/CurrentComicDisplay";
import IdentificationStagesDisplay, { isIdentificationStagesDisplayProps } from "./autoRun/components/IdentificationStagesDisplay";
import IdentifyActivityDisplay from "./identify/components/IdentifyActivityDisplay";
import IdentifyCurrentComicDisplay from "./identify/components/IdentifyCurrentComicDisplay";
import IdentifyThreeStageReview from "./identify/components/IdentifyThreeStageReview";
import { isIdentifyActivityDisplayProps, isIdentifyCurrentComicDisplayProps, isIdentifyThreeStageReviewProps } from "./identify/types";
import { EditWorkspaceDisplay } from "./edit/components/EditWorkspaceDisplay";
import { isEditWorkspaceDisplayProps } from "./edit/types";
import BulkMetadataEditor from "../BulkMetadataEditor";
import { isBulkEditorDisplayProps } from "./bulkEdit/types";
import RenamePreviewDisplay from "./rename/components/RenamePreviewDisplay";
import { isRenamePreviewDisplayProps } from "./rename/types";
import MoveWorkspace from "../MoveWorkspace";
import { isMoveWorkspaceProps } from "./move/types";

/** The single production catalog for all workspace display components. */
export const WORKSPACE_COMPONENT_REGISTRY = createWorkspaceComponentRegistry([
  defineWorkspaceComponent({ id: "current-comic", label: "Current Comic", component: CurrentComicDisplay, isProps: isCurrentComicDisplayProps }),
  defineWorkspaceComponent({ id: "identification-stages", label: "Identification Stages", component: IdentificationStagesDisplay, isProps: isIdentificationStagesDisplayProps }),
  defineWorkspaceComponent({ id: "activity", label: "Activity", component: ActivityDisplay, isProps: isActivityDisplayProps }),
  defineWorkspaceComponent({ id: "identify-current-comic", label: "Identify Current Comic", component: IdentifyCurrentComicDisplay, isProps: isIdentifyCurrentComicDisplayProps }),
  defineWorkspaceComponent({ id: "identify-activity", label: "Identify Activity", component: IdentifyActivityDisplay, isProps: isIdentifyActivityDisplayProps }),
  defineWorkspaceComponent({ id: "identify-three-stage-review", label: "Identification Review", component: IdentifyThreeStageReview, isProps: isIdentifyThreeStageReviewProps }),
  defineWorkspaceComponent({ id: "edit-metadata", label: "Edit Metadata", component: EditWorkspaceDisplay, isProps: isEditWorkspaceDisplayProps }),
  defineWorkspaceComponent({ id: "bulk-editor", label: "Bulk Metadata Editor", component: BulkMetadataEditor, isProps: isBulkEditorDisplayProps }),
  defineWorkspaceComponent({ id: "rename-preview", label: "Rename Preview", component: RenamePreviewDisplay, isProps: isRenamePreviewDisplayProps }),
  defineWorkspaceComponent({ id: "move-destinations", label: "Move Destinations", component: MoveWorkspace, isProps: isMoveWorkspaceProps }),
]);
