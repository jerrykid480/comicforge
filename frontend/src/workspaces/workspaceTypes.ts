export const WORKSPACE_COMPONENT_IDS = [
  "current-comic",
  "identification-stages",
  "activity",
  "identify-current-comic",
  "identify-activity",
  "identify-three-stage-review",
  "edit-metadata",
  "bulk-editor",
  "rename-preview",
  "move-destinations",
] as const;

export type WorkspaceComponentId = typeof WORKSPACE_COMPONENT_IDS[number];

export const WORKSPACE_IDS = [
  "auto-run",
  "identify",
  "edit",
  "bulk-edit",
  "rename",
  "move",
] as const;

export type WorkspaceId = typeof WORKSPACE_IDS[number];

export const WORKSPACE_PANEL_IDS = [
  "autorun-panel-current-identification",
  "autorun-panel-activity",
  "identify-panel-current-activity",
  "identify-panel-review",
  "edit-main",
  "bulk-edit-main",
  "rename-main",
  "move-main",
] as const;

export type WorkspacePanelId = typeof WORKSPACE_PANEL_IDS[number];

export interface WorkspacePanelDefinition {
  readonly id: WorkspacePanelId;
  readonly label: string;
  readonly componentIds: readonly WorkspaceComponentId[];
}

export interface WorkspaceDefinition {
  readonly id: WorkspaceId;
  readonly label: string;
  readonly panels: readonly WorkspacePanelDefinition[];
}
