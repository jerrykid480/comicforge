import type { MenuActionId } from "./menuOptionLibrary";

export type MenuActionHandler = () => void;
export type MenuActionRegistry = Partial<Record<MenuActionId, MenuActionHandler>>;

/** Create a component-scoped binding from stable menu action IDs to real application handlers. */
export function createMenuActionRegistry(handlers: MenuActionRegistry): MenuActionRegistry {
  return handlers;
}

/** Dispatch a stable action ID and fail loudly if a menu option has no registered handler. */
export function dispatchMenuAction(registry: MenuActionRegistry, actionId: MenuActionId): void {
  const handler = registry[actionId];
  if (!handler) throw new Error(`No menu action handler registered for: ${actionId}`);
  handler();
}
