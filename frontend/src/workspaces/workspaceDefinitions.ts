import {
  WORKSPACE_COMPONENT_IDS,
  type WorkspaceDefinition,
} from "./workspaceTypes";

export const WORKSPACE_DEFINITIONS = [
  {
    id: "auto-run",
    label: "Auto Run",
    panels: [
      {
        id: "autorun-panel-current-identification",
        label: "Current Comic & Identification Stages",
        componentIds: ["current-comic", "identification-stages"],
      },
      {
        id: "autorun-panel-activity",
        label: "Activity",
        componentIds: ["activity"],
      },
    ],
  },
  {
    id: "identify",
    label: "Identify",
    panels: [
      {
        id: "identify-panel-current-activity",
        label: "Current Comic and Activity",
        componentIds: ["identify-current-comic", "identify-activity"],
      },
      {
        id: "identify-panel-review",
        label: "Identification Review",
        componentIds: ["identify-three-stage-review"],
      },
    ],
  },
  {
    id: "edit",
    label: "Edit",
    panels: [
      {
        id: "edit-main",
        label: "Metadata",
        componentIds: ["edit-metadata"],
      },
    ],
  },
  {
    id: "bulk-edit",
    label: "Bulk Edit",
    panels: [
      {
        id: "bulk-edit-main",
        label: "Bulk Metadata",
        componentIds: ["bulk-editor"],
      },
    ],
  },
  {
    id: "rename",
    label: "Rename",
    panels: [
      {
        id: "rename-main",
        label: "Rename Preview",
        componentIds: ["rename-preview"],
      },
    ],
  },
  {
    id: "move",
    label: "Move",
    panels: [
      {
        id: "move-main",
        label: "Move Destinations",
        componentIds: ["move-destinations"],
      },
    ],
  },
] as const satisfies readonly WorkspaceDefinition[];

export function validateWorkspaceDefinitions(
  definitions: readonly WorkspaceDefinition[],
  availableComponentIds: ReadonlySet<string> = new Set(WORKSPACE_COMPONENT_IDS),
): string[] {
  const errors: string[] = [];
  const workspaceIds = new Set<string>();
  const panelIds = new Set<string>();

  for (const workspace of definitions) {
    if (workspaceIds.has(workspace.id)) {
      errors.push(`Duplicate workspace ID: ${workspace.id}`);
    }
    workspaceIds.add(workspace.id);

    if (!workspace.label.trim()) {
      errors.push(`Workspace ${workspace.id} has an empty label`);
    }
    if (workspace.panels.length < 1 || workspace.panels.length > 2) {
      errors.push(`Workspace ${workspace.id} must have one or two panels`);
    }

    const componentIds = new Set<string>();
    for (const panel of workspace.panels) {
      if (panelIds.has(panel.id)) {
        errors.push(`Duplicate panel ID: ${panel.id}`);
      }
      panelIds.add(panel.id);

      if (!panel.label.trim()) {
        errors.push(`Panel ${panel.id} has an empty label`);
      }
      if (panel.componentIds.length === 0) {
        errors.push(`Panel ${panel.id} must contain at least one component`);
      }

      for (const componentId of panel.componentIds) {
        if (!availableComponentIds.has(componentId)) {
          errors.push(`Panel ${panel.id} references unknown component: ${componentId}`);
        }
        if (componentIds.has(componentId)) {
          errors.push(`Workspace ${workspace.id} places component more than once: ${componentId}`);
        }
        componentIds.add(componentId);
      }
    }
  }

  return errors;
}

export function assertWorkspaceDefinitionsValid(
  definitions: readonly WorkspaceDefinition[] = WORKSPACE_DEFINITIONS,
): void {
  const errors = validateWorkspaceDefinitions(definitions);
  if (errors.length > 0) {
    throw new Error(`Invalid workspace definitions:\n${errors.map((error) => `- ${error}`).join("\n")}`);
  }
}

export function getWorkspaceDefinition(id: WorkspaceDefinition["id"]): WorkspaceDefinition {
  const definition = WORKSPACE_DEFINITIONS.find((workspace) => workspace.id === id);
  if (!definition) throw new Error(`Unknown workspace: ${id}`);
  return definition;
}

assertWorkspaceDefinitionsValid();
