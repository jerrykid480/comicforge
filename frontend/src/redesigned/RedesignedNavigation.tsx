import { useEffect, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Menu, Settings, X } from "lucide-react";
import type { MenuOption, MenuOptionId } from "../navigation/menuOptionLibrary";

type RedesignedWorkspaceMenuProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  options: readonly MenuOption[];
  settingsOption: MenuOption;
  onSelect: (optionId: MenuOptionId) => void;
};

export function RedesignedWorkspaceMenu({
  open,
  onOpenChange,
  options,
  settingsOption,
  onSelect,
}: RedesignedWorkspaceMenuProps) {
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!open) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    closeButtonRef.current?.focus();
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") onOpenChange(false);
    };
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener("keydown", closeOnEscape);
      triggerRef.current?.focus();
    };
  }, [open, onOpenChange]);

  const drawer = open ? createPortal(
    <div className="redesigned-app redesigned-menu-portal">
      <div className="redesigned-menu-overlay">
        <button type="button" className="redesigned-menu-backdrop" aria-label="Close workspace navigation" onClick={() => onOpenChange(false)} />
        <section className="redesigned-menu-drawer" role="dialog" aria-modal="true" aria-labelledby="redesigned-menu-title">
          <header className="redesigned-menu-header">
            <div><p className="redesigned-menu-eyebrow">COMICFORGE</p><h2 id="redesigned-menu-title">Navigation</h2></div>
            <button ref={closeButtonRef} type="button" className="redesigned-menu-close" aria-label="Close workspace navigation" onClick={() => onOpenChange(false)}><X size={19} aria-hidden="true" /></button>
          </header>
          <nav className="redesigned-menu-panel" role="menu" aria-label="Workspaces">
            {options.map((option) => {
              const Icon = option.icon;
              return <button type="button" role="menuitem" key={option.id} onClick={() => { onOpenChange(false); onSelect(option.id); }}>
                <Icon size={18} aria-hidden="true" /><span>{option.label}</span>
              </button>;
            })}
          </nav>
          <div className="redesigned-menu-footer">
            <button type="button" role="menuitem" onClick={() => { onOpenChange(false); onSelect(settingsOption.id); }}>
              <Settings size={18} aria-hidden="true" /><span>{settingsOption.label}</span>
            </button>
          </div>
        </section>
      </div>
    </div>,
    document.body,
  ) : null;

  return (
    <>
      <div className="redesigned-menu">
        <button
          ref={triggerRef}
          type="button"
          className="redesigned-menu-trigger"
          aria-label="Open workspace navigation"
          aria-haspopup="dialog"
          aria-expanded={open}
          onClick={() => onOpenChange(!open)}
        >
          <Menu size={19} aria-hidden="true" />
          <span>Workspaces</span>
        </button>
      </div>
      {drawer}
    </>
  );
}

export function RedesignedWorkspaceActions({ children }: { children: ReactNode }) {
  return (
    <nav className="redesigned-workspace-actions" aria-label="Current workspace actions">
      {children}
    </nav>
  );
}
