import { CheckCircle2, Filter, Search, X } from "lucide-react";
import type { IdentifyThreeStageReviewProps } from "../types";

export default function IdentifyThreeStageReview({
  identifyStage, setIdentifyStage, identifyBusy, seriesSearchQuery, setSeriesSearchQuery,
  rerunSeriesSearch, seriesFilterOpen, setSeriesFilterOpen, seriesFilterQuery, setSeriesFilterQuery,
  resultLayout, setResultLayout, previouslyTaggedCandidate, selectedVolume, loadIssuesForVolume,
  filteredSeriesCandidates, normalizedSeriesFilterQuery, seriesCandidates, collectedRangeHint,
  issueCandidates, selectedIssue, setSelectedIssue, activeResult, coverPreviewRevision, applyIdentifiedMatch,
}: IdentifyThreeStageReviewProps) {
  return (
    <>
      <nav className="identify-workflow-steps" aria-label="Identification stages">
        <button type="button" aria-current={identifyStage === "series" ? "step" : undefined} className={identifyStage === "series" ? "active" : selectedVolume ? "complete" : ""} onClick={() => setIdentifyStage("series")}>1 <span>Series</span></button>
        <button type="button" aria-current={identifyStage === "issues" ? "step" : undefined} className={identifyStage === "issues" ? "active" : selectedIssue ? "complete" : ""} disabled={!selectedVolume} onClick={() => setIdentifyStage("issues")}>2 <span>Issue</span></button>
        <button type="button" aria-current={identifyStage === "review" ? "step" : undefined} className={identifyStage === "review" ? "active" : ""} disabled={!selectedIssue} onClick={() => setIdentifyStage("review")}>3 <span>Final Review</span></button>
      </nav>
    <div className="identify-stage-content">
                  {identifyStage === "series" && <>
                    <div className="identify-stage-heading"><div><p className="eyebrow">STEP 1</p><h3>Choose the correct series</h3><span>Compare cover art, publisher, year, issue count, and match evidence.</span></div><div className="result-layout-toggle"><button className={resultLayout === "grid" ? "active" : ""} onClick={() => setResultLayout("grid")}>Covers</button><button className={resultLayout === "list" ? "active" : ""} onClick={() => setResultLayout("list")}>List</button></div></div>
                    <div className="series-search-controls">
                      <div className="series-filter-controls" data-testid="series-filter-controls">
                        <button type="button" className="icon-button series-filter-toggle" aria-label={seriesFilterOpen ? "Close result filter" : "Filter series results"} aria-expanded={seriesFilterOpen} aria-pressed={seriesFilterOpen} onClick={() => { if (seriesFilterOpen) { setSeriesFilterOpen(false); setSeriesFilterQuery(""); } else { setSeriesFilterOpen(true); } }}><Filter size={16} /></button>
                        {seriesFilterOpen && <div className="series-filter-inline" role="search" data-testid="series-filter-inline"><input type="search" aria-label="Filter displayed series results" value={seriesFilterQuery} onChange={(event) => setSeriesFilterQuery(event.target.value)} placeholder="Filter displayed results..." autoFocus /><button type="button" className="icon-button" aria-label="Dismiss result filter" onClick={() => { setSeriesFilterOpen(false); setSeriesFilterQuery(""); }}><X size={15} /></button></div>}
                      </div>
                      <form className="series-search-form" onSubmit={(event) => { event.preventDefault(); void rerunSeriesSearch(); }}><label htmlFor="series-search-query">Series search</label><input id="series-search-query" value={seriesSearchQuery} onChange={(event) => setSeriesSearchQuery(event.target.value)} placeholder="Enter series title" /><button className="secondary-button" type="submit" disabled={identifyBusy || !seriesSearchQuery.trim()}><Search size={14} /> Re-search</button></form>
                    </div>
                    <div className={resultLayout === "grid" ? "series-result-grid" : "series-result-list"}>
                      {previouslyTaggedCandidate && <button
                        type="button"
                        data-testid="previously-tagged-series-candidate"
                        className={"series-result-card previously-tagged-series-card" + (selectedVolume?.id === previouslyTaggedCandidate.volume?.id ? " selected" : "")}
                        onClick={() => void loadIssuesForVolume(previouslyTaggedCandidate.volume)}
                      >
                        <img src={previouslyTaggedCandidate.volume?.image?.medium_url ?? previouslyTaggedCandidate.volume?.image?.small_url ?? previouslyTaggedCandidate.volume?.image?.thumb_url ?? ""} alt="" />
                        <span className="series-result-copy">
                          <span className="previously-tagged-status"><small className="previously-tagged-label">Previously tagged</small><small className="verification-failed-badge">Failed verification</small></span>
                          <strong>{previouslyTaggedCandidate.volume?.name}</strong>
                          <small>{previouslyTaggedCandidate.volume?.start_year ?? "Year unknown"} · {previouslyTaggedCandidate.volume?.publisher?.name ?? previouslyTaggedCandidate.volume?.publisher ?? "Publisher unknown"}</small>
                          <small>{previouslyTaggedCandidate.volume?.count_of_issues ?? "?"} issues · ComicVine #{previouslyTaggedCandidate.volume?.id}{previouslyTaggedCandidate.saved_issue_id ? " · Saved issue ID " + previouslyTaggedCandidate.saved_issue_id : ""}</small>
                          <small className="series-evidence">{previouslyTaggedCandidate.verification?.reason ?? "Did not pass automatic identification checks."}</small>
                        </span>
                      </button>}
                      {filteredSeriesCandidates.map((candidate) => { const volume = candidate.volume; const selected = selectedVolume?.id === volume.id; const publisher = volume.publisher?.name ?? volume.publisher ?? "Publisher unknown"; return <button key={volume.id} className={"series-result-card" + (selected ? " selected" : "")} onClick={() => void loadIssuesForVolume(volume)}><img src={volume.image?.medium_url ?? volume.image?.small_url ?? volume.image?.thumb_url ?? ""} alt={volume.name + " series cover"} /><span className="series-result-copy"><strong>{volume.name}</strong><small>{volume.start_year ?? "Year unknown"} · {publisher}</small><small>{volume.count_of_issues ?? "?"} issues · ComicVine #{volume.id}</small><small className="series-evidence">{candidate.evidence?.filter((e: any) => e.score !== 0).map((e: any) => e.explanation).join(" ")}</small></span><span className="candidate-score">{candidate.score} pts</span></button>; })}
                      {normalizedSeriesFilterQuery && seriesCandidates.length > 0 && filteredSeriesCandidates.length === 0 && <p className="muted series-filter-empty" role="status">No series candidates match this filter.</p>}
                    </div>
                    {!seriesCandidates.length && !previouslyTaggedCandidate && <p className="muted">{identifyBusy ? "Waiting for series search..." : "No series results yet."}</p>}
                  </>}
                  {identifyStage === "issues" && <>
                    {collectedRangeHint && <p className="collected-range-hint">The embedded Number is a collected-issue range, separate from the provider publication issue number.</p>}
                    {issueCandidates.length > 0 ? <div className="issue-browser">
                      <div className="issue-browser-list" role="listbox" aria-label="Issues in selected series">
                        {issueCandidates.map((candidate) => {
                          const issue = candidate.issue;
                          const issueCover = issue.image?.medium_url ?? issue.image?.small_url ?? issue.image?.thumb_url;
                          const selected = selectedIssue?.id === issue.id;
                          return <button
                            key={issue.id}
                            type="button"
                            role="option"
                            aria-selected={selected}
                            className={"issue-browser-item" + (selected ? " selected" : "")}
                            onClick={() => setSelectedIssue(issue)}
                          >
                            {issueCover ? <img loading="lazy" src={issueCover} alt={"Cover for issue " + (issue.issue_number ?? "unknown")} /> : <span className="issue-cover-placeholder">No cover</span>}
                            <strong>#{issue.issue_number ?? "?"}</strong>
                            <span>{issue.name || "Untitled issue"}</span>
                            <small>{issue.cover_date ?? "Date unknown"}</small>
                            {selected && <CheckCircle2 size={16} className="file-valid" />}
                          </button>;
                        })}
                      </div>
                      <aside className="issue-cover-preview" aria-live="polite">
                        {selectedIssue ? <>
                          <div className="issue-cover-preview-image">
                            <img src={selectedIssue.image?.medium_url ?? selectedIssue.image?.small_url ?? selectedIssue.image?.thumb_url ?? ""} alt={"Cover for issue " + (selectedIssue.issue_number ?? "")} />
                          </div>
                          <div className="issue-cover-preview-details">
                            <strong>#{selectedIssue.issue_number ?? "?"}{selectedIssue.name ? " · " + selectedIssue.name : ""}</strong>
                            <span>{selectedIssue.cover_date ?? "Date unknown"}</span>
                            <small>ComicVine issue #{selectedIssue.id}</small>
                          </div>
                        </> : <p className="muted">Select an issue to view its cover.</p>}
                      </aside>
                    </div> : <p className="muted">{selectedVolume ? (identifyBusy ? "Loading all issues from this series..." : "No issue records are available for this series.") : "Select a series above to continue."}</p>}
                  </>}
                  {identifyStage === "review" && selectedIssue && selectedVolume && <>
                    <div className="identify-stage-heading"><div><p className="eyebrow">STEP 3</p><h3>Final Review</h3><span>Compare the local and ComicVine covers before accepting this match.</span></div></div>
                    <div className="review-cover-pair"><div><span>Your comic</span><img src={activeResult ? "/api/comics/cover-preview?path=" + encodeURIComponent(activeResult.path) + "&v=" + coverPreviewRevision : ""} alt="Local comic cover" /></div><div><span>ComicVine candidate</span><img src={selectedIssue.image?.medium_url ?? selectedIssue.image?.small_url ?? selectedIssue.image?.thumb_url ?? ""} alt="Selected ComicVine issue cover" /></div></div>
                    <div className="review-match-facts"><strong>{selectedVolume.name} #{selectedIssue.issue_number ?? "?"}</strong><span>{selectedVolume.publisher?.name ?? selectedVolume.publisher ?? "Publisher unknown"} · {selectedIssue.cover_date ?? "Date unknown"}</span><span>Volume ID {selectedVolume.id} · Issue ID {selectedIssue.id}</span></div>
                    <p className="review-safety-note">This adds a proposal to the workspace only. The comic archive is not modified.</p>
                  </>}
                </div>
                <footer className="identify-footer">
                  <span>{identifyStage === "series" ? (normalizedSeriesFilterQuery ? filteredSeriesCandidates.length + " of " + seriesCandidates.length + " series candidates" : seriesCandidates.length + " series candidates") : identifyStage === "issues" ? issueCandidates.length + " issue candidates in selected series" : "Ready to accept issue ID " + selectedIssue?.id}</span>
                  {identifyStage === "issues" && <button className="secondary-button" onClick={() => setIdentifyStage("series")}>Back to series</button>}
                  {identifyStage === "review" && <button className="secondary-button" onClick={() => setIdentifyStage("issues")}>Back to issues</button>}
                  {identifyStage === "issues" && <button className="primary-button" disabled={!selectedIssue} onClick={() => setIdentifyStage("review")}>Review match</button>}
                  {identifyStage === "review" && <button className="primary-button" disabled={!selectedVolume || !selectedIssue || identifyBusy} onClick={applyIdentifiedMatch}>Accept ComicVine Match</button>}
                </footer>
    </>
  );
}
