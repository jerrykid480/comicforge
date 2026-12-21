# ComicSmith Changelog

Notable user-visible changes merged into the default branch. This is a concise release history, not a substitute for PR descriptions or commit history.

## 2026-12-21

- Move archive inspection details (format, page count, file size, metadata source, and cover entry) beneath the cover image in a compact layout. Color the metadata source green when its XML validates against the pinned v2.0 schema and red when it does not, with hover explanations. Remove the archive entry count from the display.

- Preview a ComicSmith ComicVine provenance line in amber before save, replacing prior ComicTagger/InkTag attribution while preserving unrelated Notes text. Include the application version, retrieval timestamp, ComicVine Volume ID and Issue ID, and the actual pinned ComicInfo schema version.

- **PR #28:** Normalize legacy ComicInfo Page DoublePage values such as True, False, 1, and 0 into schema-valid lowercase XML booleans during metadata save; reject invalid values.
- **PR #27:** Render and edit ComicVine Summary HTML in the metadata editor while sanitizing displayed markup.
- **PR #26:** Enable metadata saving for CBR by converting to CBZ on explicit save. Validate the staged archive before installation and delete the source CBR only after successful installation.
- **PR #25:** Map ComicVine issue credits and related entities into ComicInfo fields. Add per-field proposal checkboxes, with uncheck restoring original values and recheck reusing the loaded proposal.
- **PR #23:** Add the five-section ComicInfo metadata editor and safe CBZ metadata saves with schema validation and atomic replacement. No backup is created.
- **PR #22:** Align the normalized metadata model and writer with the pinned ComicInfo v2.0 schema and add schema validation/governance.
- **PR #21:** Isolate Auto Identify sessions, abort stale requests, and reset temporary state when closing or switching comics.
- **PR #20:** Conservatively auto-select unambiguous series and issue matches while preserving explicit final review.
- **PR #19:** Resolve saved ComicVine identifiers before broad series searches to reduce unnecessary API calls.
- **PR #18:** Correct the ComicVine issue-list volume filter.
- **PR #16:** Redesign identification as Series, Issues, and Review stages with cover-first galleries and side-by-side cover review.
- **PR #14:** Validate issue candidates against the selected ComicVine volume and filter exact issue matches.
- **PR #13:** Add the interactive ComicVine Auto Identify workflow.
- **PR #11:** Harden ComicVine API usage, pagination, saved-ID lookup, caching, and request handling.
- **PR #10:** Add the ComicVine provider foundation and collected-edition matching groundwork.
- **PR #7:** Redesign the inspection workspace with top menu and split details.
- **PR #6:** Add SQLite cache lifecycle and management.
- **PR #3:** Add safe CBZ/CBR cover previews.
- **PR #2:** Add modal comic inspection details.
- **PR #1:** Add mapped folder/file selection and initial safe archive services.

For exact implementation scope, test evidence, and discussion, use the linked pull requests in ROADMAP.md.


## Unreleased
- Add a confirmed **Clear all tags** action to the metadata editor. It clears editable ComicInfo fields and page-level tags in the current draft without touching comic images, and changes are written only when the user saves.
