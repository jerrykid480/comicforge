async function postComicVine<T = any>(endpoint: string, body: Record<string, unknown>, signal?: AbortSignal): Promise<T> {
  const response = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    signal,
    body: JSON.stringify(body),
  });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "ComicVine request failed.");
  return payload as T;
}

export function searchComicVineSeries(body: Record<string, unknown>, signal?: AbortSignal) {
  return postComicVine("/api/providers/comicvine/search", body, signal);
}

export function loadComicVineIssues(body: Record<string, unknown>, signal?: AbortSignal) {
  return postComicVine("/api/providers/comicvine/issues", body, signal);
}

export function fetchComicVineIssueMetadata(body: Record<string, unknown>, signal?: AbortSignal) {
  return postComicVine("/api/providers/comicvine/issue-metadata", body, signal);
}
