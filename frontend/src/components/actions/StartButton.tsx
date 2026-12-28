import { useRef, useState } from "react";

type Props = {
  onClick: () => void | Promise<void>;
  disabled?: boolean;
  loading?: boolean;
  loadingLabel?: string;
  className?: string;
  dataWorkspaceOption?: string;
};

export default function StartButton({
  onClick,
  disabled = false,
  loading = false,
  loadingLabel = "Starting...",
  className = "",
  dataWorkspaceOption,
}: Props) {
  const [starting, setStarting] = useState(false);
  const startingRef = useRef(false);
  const isBusy = loading || starting;

  async function handleClick() {
    if (disabled || isBusy || startingRef.current) return;
    startingRef.current = true;
    setStarting(true);
    try {
      await onClick();
    } finally {
      startingRef.current = false;
      setStarting(false);
    }
  }

  return (
    <button
      type="button"
      className={`primary-button start-button${className ? ` ${className}` : ""}`}
      data-workspace-option={dataWorkspaceOption}
      disabled={disabled || isBusy}
      aria-busy={isBusy}
      onClick={() => void handleClick()}
    >
      {isBusy ? loadingLabel : "Start"}
    </button>
  );
}
