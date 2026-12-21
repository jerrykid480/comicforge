type Candidate = any;

export function selectSeriesCandidate(candidates: Candidate[], payload: any, allowComposite = false): { candidate: Candidate | null; reason: string } {
  const savedIssue = payload.saved_issue_resolution?.issue;
  const savedVolumeId = Number(payload.saved_issue_resolution?.volume?.id ?? savedIssue?.volume?.id);
  if (payload.search_skipped_for_verified_saved_id && payload.saved_id_verification?.verified) {
    const saved = candidates.find((candidate) => Number(candidate.volume?.id) === savedVolumeId);
    if (saved) return { candidate: saved, reason: "verified saved ComicVine ID and cover" };
  }
  const filenameIds = new Set<number>((payload.filename_candidate_ids ?? []).map((id: number) => Number(id)));
  const eligible = candidates.filter((candidate) => {
    if (payload.deep_search_triggered && (!filenameIds.size || !filenameIds.has(Number(candidate.volume?.id)))) return false;
    const evidence = candidate.evidence ?? [];
    const title = evidence.find((item: any) => item.code === "series_title");
    const titleSupported = title && (["exact", "close"].includes(title.status) || (allowComposite && title.status === "composite"));
    const conflict = evidence.some((item: any) =>
      (item.code === "publisher" && item.status === "conflict")
      || (item.code === "start_year" && item.status === "conflict")
    );
    return titleSupported && !conflict && Number(candidate.score) >= 50;
  });
  const first = eligible[0];
  const second = eligible[1];
  return first && (!second || Number(first.score) - Number(second.score) >= 15)
    ? { candidate: first, reason: "clear title, publisher, and year evidence" }
    : { candidate: null, reason: "series candidates remain ambiguous" };
}

export function selectIssueCandidate(
  candidates: Candidate[], requestedNumber: string, wantedYear: string,
  preferredSavedIssueId: number | null, collectedRangeHint: boolean,
): Candidate | null {
  const savedMatches = preferredSavedIssueId
    ? candidates.filter((candidate) => Number(candidate.issue?.id) === Number(preferredSavedIssueId))
    : [];
  if (savedMatches.length === 1) return savedMatches[0];
  if (savedMatches.length > 1) return null;
  const exact = requestedNumber.trim() ? candidates.filter((candidate) =>
    normalizeIssueNumber(candidate.issue?.issue_number) === normalizeIssueNumber(requestedNumber)
  ) : [];
  const covers = exact.filter((candidate) => candidate.cover_verification?.status === "match");
  const years = wantedYear ? exact.filter((candidate) =>
    String(candidate.issue?.cover_date ?? "").slice(0, 4) === wantedYear
  ) : [];
  const rangeMatches = collectedRangeHint ? candidates.filter((candidate) =>
    (candidate.evidence ?? []).some((item: any) => item.code === "contained_issue_range" && item.status === "exact")
  ) : [];
  const countMatches = collectedRangeHint ? candidates.filter((candidate) =>
    (candidate.evidence ?? []).some((item: any) => item.code === "contained_issue_count" && item.status === "match")
  ) : [];
  const rangeCovers = rangeMatches.filter((candidate) => candidate.cover_verification?.status === "match");
  const countCovers = countMatches.filter((candidate) => candidate.cover_verification?.status === "match");
  const countYears = wantedYear ? countMatches.filter((candidate) =>
    String(candidate.issue?.cover_date ?? "").slice(0, 4) === wantedYear
  ) : [];
  if (rangeCovers.length === 1) return rangeCovers[0];
  if (rangeCovers.length > 1) return null;
  if (rangeMatches.length === 1 && rangeMatches[0].cover_verification?.status !== "mismatch") return rangeMatches[0];
  if (rangeMatches.length > 1) return null;
  if (countCovers.length === 1) return countCovers[0];
  if (countYears.length === 1) return countYears[0];
  if (covers.length === 1) return covers[0];
  if (covers.length > 1) return null;
  if (requestedNumber.trim() && years.length === 1) return years[0];
  if (requestedNumber.trim() && !wantedYear && exact.length === 1) return exact[0];
  return null;
}

export function normalizeIssueNumber(value: unknown): string {
  const raw = String(value ?? "").trim().toLocaleLowerCase();
  const match = raw.match(/^0*(\d+)(?:\.(\d+))?([a-z]{0,3})$/i);
  if (!match) return raw;
  return String(Number(match[1])) + (match[2] !== undefined ? "." + match[2] : "") + match[3].toLocaleLowerCase();
}

export function filenamePublicationYear(path: string | null | undefined): string | null {
  const filename = String(path ?? "").split(/[\\/]/).pop() ?? "";
  const matches = Array.from(filename.matchAll(/\b((?:19|20)\d{2})\b/g));
  if (!matches.length) return null;
  const issue = filename.match(/#\s*-?\d+(?:\.\d+)?(?:-\d+)?[A-Za-z]{0,3}|(?:^|[\s._-])\d{1,3}(?:\.\d+)?(?:-\d+)?[A-Za-z]{0,3}(?=\s*(?:\(|\[|\.))/i);
  if (!issue) return matches[matches.length - 1][1];
  const issueIndex = issue.index ?? -1;
  const yearsAfterIssue = matches.filter((match) => (match.index ?? -1) > issueIndex);
  return yearsAfterIssue.length ? yearsAfterIssue[yearsAfterIssue.length - 1][1] : null;
}


export function selectSeriesFromCrossVolumeIssues(
  possibleVolumes: Candidate[], issueCandidates: Candidate[],
  requestedIssueNumber: string, issueYear: string | null,
): { volume: any; candidates: Candidate[]; issue: any; coverMatch: boolean; yearMatch: boolean } | null {
  const volumesById = new Map(possibleVolumes.map((candidate) => [Number(candidate.volume?.id), candidate.volume]));
  const exact = issueCandidates.filter((item) =>
    normalizeIssueNumber(item.issue?.issue_number) === normalizeIssueNumber(requestedIssueNumber)
  );
  const yearMatches = issueYear
    ? exact.filter((item) => String(item.issue?.cover_date ?? "").slice(0, 4) === issueYear)
    : exact;
  const matches: Array<{ volume: any; candidates: Candidate[]; issue: any; coverMatch: boolean; yearMatch: boolean }> = [];
  for (const item of exact) {
    const volumeId = Number(String(item.issue?.volume?.id ?? "").split("-").pop());
    const volume = volumesById.get(volumeId);
    if (!volume) continue;
    matches.push({
      volume,
      candidates: issueCandidates.filter((candidate) =>
        Number(String(candidate.issue?.volume?.id ?? "").split("-").pop()) === volumeId
      ),
      issue: item.issue,
      coverMatch: item.cover_verification?.status === "match",
      yearMatch: yearMatches.some((match) => Number(match.issue?.id) === Number(item.issue?.id)),
    });
  }
  const coverMatches = matches.filter((item) => item.coverMatch);
  const datedMatches = matches.filter((item) => item.yearMatch);
  return coverMatches.length === 1
    ? coverMatches[0]
    : coverMatches.length === 0 && datedMatches.length === 1
      ? datedMatches[0]
      : coverMatches.length === 0 && !issueYear && matches.length === 1
        ? matches[0]
        : null;
}
