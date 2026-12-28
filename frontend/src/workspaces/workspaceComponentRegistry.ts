import { createElement, type Attributes, type ComponentType, type ReactNode } from "react";
import type { WorkspaceComponentId, WorkspaceDefinition } from "./workspaceTypes";

export interface WorkspaceComponentRegistration {
  readonly id: WorkspaceComponentId;
  readonly label: string;
  render(context: unknown): ReactNode;
}

export type WorkspaceComponentRegistry = ReadonlyMap<
  WorkspaceComponentId,
  WorkspaceComponentRegistration
>;

interface WorkspaceComponentDefinition<Props extends object> {
  readonly id: WorkspaceComponentId;
  readonly label: string;
  readonly component: ComponentType<Props>;
  readonly isProps: (value: unknown) => value is Props;
}

/**
 * Defines a registered React display unit with a runtime-checked, typed context.
 * The registry erases each component's props type only after its type guard has
 * validated the workspace context supplied at render time.
 */
export function defineWorkspaceComponent<Props extends object>(
  definition: WorkspaceComponentDefinition<Props>,
): WorkspaceComponentRegistration {
  return {
    id: definition.id,
    label: definition.label,
    render(context: unknown): ReactNode {
      if (!definition.isProps(context)) {
        throw new TypeError(`Invalid context supplied to workspace component "${definition.id}"`);
      }
      return createElement(definition.component, context as Props & Attributes);
    },
  };
}

export function createWorkspaceComponentRegistry(
  registrations: readonly WorkspaceComponentRegistration[],
): WorkspaceComponentRegistry {
  const registry = new Map<WorkspaceComponentId, WorkspaceComponentRegistration>();
  for (const registration of registrations) {
    if (registry.has(registration.id)) {
      throw new Error(`Duplicate workspace component registration: ${registration.id}`);
    }
    if (!registration.label.trim()) {
      throw new Error(`Workspace component "${registration.id}" must have a label`);
    }
    registry.set(registration.id, registration);
  }
  return registry;
}

export function getMissingWorkspaceComponents(
  definition: WorkspaceDefinition,
  registry: WorkspaceComponentRegistry,
): WorkspaceComponentId[] {
  const missing = new Set<WorkspaceComponentId>();
  for (const panel of definition.panels) {
    for (const componentId of panel.componentIds) {
      if (!registry.has(componentId)) missing.add(componentId);
    }
  }
  return [...missing];
}

export function renderWorkspaceComponent(
  registry: WorkspaceComponentRegistry,
  id: WorkspaceComponentId,
  context: unknown,
): ReactNode {
  const registration = registry.get(id);
  if (!registration) {
    throw new Error(`Workspace component is not registered: ${id}`);
  }
  return registration.render(context);
}
