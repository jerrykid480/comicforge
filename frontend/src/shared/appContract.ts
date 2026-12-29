import { useEffect, useState } from "react";
import { MAX_BULK_COMIC_ITEMS } from "./limits";

export type JobStatus =
  | "queued"
  | "running"
  | "completed"
  | "completed_with_errors"
  | "failed"
  | "cancel_requested"
  | "cancelled";
export type JobItemStatus =
  | "pending"
  | "running"
  | "saved"
  | "unchanged"
  | "unmatched"
  | "failed"
  | "skipped";

export type AppContract = {
  version: number;
  limits: { max_bulk_comic_items: number };
  rename: {
    default_format: string;
    default_issue_padding: number;
    default_volume_padding: number;
    padding_values: number[];
    format_max_length: number;
  };
  auto_run: {
    job_statuses: JobStatus[];
    active_job_statuses: JobStatus[];
    terminal_job_statuses: JobStatus[];
    error_job_statuses: JobStatus[];
    item_statuses: JobItemStatus[];
  };
};

export const FALLBACK_APP_CONTRACT: AppContract = {
  version: 1,
  limits: { max_bulk_comic_items: MAX_BULK_COMIC_ITEMS },
  rename: {
    default_format: "{series} #{issue} ({year})",
    default_issue_padding: 3,
    default_volume_padding: 2,
    padding_values: [0, 2, 3, 4, 5],
    format_max_length: 240,
  },
  auto_run: {
    job_statuses: ["queued", "running", "completed", "completed_with_errors", "failed", "cancel_requested", "cancelled"],
    active_job_statuses: ["queued", "running", "cancel_requested"],
    terminal_job_statuses: ["completed", "completed_with_errors", "failed", "cancelled"],
    error_job_statuses: ["completed_with_errors", "failed", "cancelled"],
    item_statuses: ["pending", "running", "saved", "unchanged", "unmatched", "failed", "skipped"],
  },
};

let request: Promise<AppContract> | null = null;

function loadAppContract(): Promise<AppContract> {
  if (!request) {
    request = fetch("/api/app-contract")
      .then(async (response) => {
        if (!response.ok) throw new Error("Unable to load application settings contract.");
        return response.json() as Promise<AppContract>;
      })
      .catch((error) => {
        request = null;
        throw error;
      });
  }
  return request;
}

export function useAppContract() {
  const [contract, setContract] = useState<AppContract>(FALLBACK_APP_CONTRACT);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    loadAppContract().then(
      (value) => { if (active) setContract(value); },
      (reason) => { if (active) setError(reason instanceof Error ? reason.message : "Unable to load application settings contract."); },
    );
    return () => { active = false; };
  }, []);

  return { contract, error };
}
