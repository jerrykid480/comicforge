import { useEffect, type ReactNode } from "react";
import { Menu } from "lucide-react";
import type { MenuOption, MenuOptionId } from "../navigation/menuOptionLibrary";

type RedesignedWorkspaceMenuProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  options: readonly MenuOption[];
  onSelect: (optionId: MenuOptionId) => void;
};

export function RedesignedWorkspaceMenu({
  open,
  onOpenChange,
  options,
  onSelect,
}: RedesignedWorkspaceMenuProps) {
  useEffect(() => {
    if (!open) return;
    const closeOnOutsidePointer = (event: PointerEvent) => {
      if (!(event.target as HTMLElement).closest(".redesigned-menu")) onOpenChange(false);
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") onOpenChange(false);
    };
    document.addEventListener("pointerdown", closeOnOutsidePointer);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutsidePointer);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [open, onOpenChange]);

  return (
    <div className="redesigned-menu">
      <button
        type="button"
        className="redesigned-menu-trigger"
        aria-label="Open workspace navigation"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => onOpenChange(!open)}
      >
        <Menu size={19} aria-hidden="true" />
        <span>Workspaces</span>
      </button>
      {open && (
        <div className="redesigned-menu-panel" role="menu" aria-label="Workspaces">
          {options.map((option) => {
            const Icon = option.icon;
            return (
              <button
                type="button"
                role="menuitem"
                key={option.id}
                onClick={() => {
                  onOpenChange(false);
                  onSelect(option.id);
                }}
              >
                <Icon size={17} aria-hidden="true" />
                <span>{option.label}</span>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

export function RedesignedWorkspaceActions({ children }: { children: ReactNode }) {
  return (
    <nav className="redesigned-workspace-actions" aria-label="Current workspace actions">
      {children}
    </nav>
  );
}
