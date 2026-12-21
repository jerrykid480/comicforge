# ComicSmith Product and Architecture Decisions

This is the durable record of decisions that should not depend on conversation history. Update it when a decision is made, superseded, or materially clarified.

## Product scope
- ComicSmith is an independent self-hosted comic metadata identification and management application.
- It is not a comic reader or a replacement for Kavita. Reading, reading progress, and general-purpose library browsing are out of scope.
- Prioritize correct identification, explainable evidence, explicit review, and safe writes over unattended speed.
- Keep single-comic workflows reliable before adding batch operations.

## Architecture
- Backend: Python with FastAPI.
- Frontend: React and TypeScript, compiled into static assets served by FastAPI.
- Deployment target: one Docker image and one running container.
- Comic processing remains Python-only. Do not introduce a .NET worker/runtime.
- Reuse proven ComicTagger/InkTag domain techniques selectively behind ComicSmith-owned interfaces. Do not import either desktop UI or wholesale application architecture.
- Keep core archive, provider, metadata, and matching services independent of HTTP/UI orchestration.

## Identification and ComicVine
- Series search and issue search are distinct workflows.
- An issue candidate must belong to the selected, independently verified ComicVine volume. Never fill a missing exact issue match with unrelated issues.
- Saved ComicVine Issue IDs and Volume IDs are separate identifiers and must be resolved/validated appropriately.
- Existing ComicInfo and filename clues are evidence, not unquestionable truth.
- Auto-selection is conservative. Evidence scores are not probabilities. Ambiguous variants and conflicts require manual selection.
- Identification and accepting a match do not write to the comic archive. The user must explicitly save metadata.
- Cancelling or switching comics invalidates the current identification session and its outstanding requests. Persistent provider cache is not cleared as part of session reset.
- Keep provider calls bounded, paced, cached, size-limited, and rate-limit aware.

## ComicInfo schema and metadata
- Production writes target the repository-pinned stable ComicInfo v2.0 XSD. Do not silently promote draft or newer schemas.
- Schema updates are monitored separately and require reviewed model, serializer, UI, and regression-test changes before adoption.
- Validate serialized XML against the pinned schema before staging it into an archive.
- Creator roles are serialized as their ComicInfo elements with comma-separated names where the format requires it.
- Keep Notes, Review, and Web distinct. When a ComicVine match is accepted, stage a ComicSmith provenance line in Notes, replacing existing ComicTagger/InkTag/ComicSmith attribution while retaining unrelated user-written Notes text. Show the change in amber before save and use the existing per-field checkbox to accept or revert it. Include the ComicSmith application version, retrieval timestamp, matched ComicVine Volume ID and Issue ID, and the exact pinned ComicInfo schema version used for validation.
- The current v2.0 writer emits supported fields and does not guarantee preservation of unknown elements, root attributes, draft-only extensions, or unsupported attributes. This limitation is tracked in KNOWN_ISSUES.md and must remain visible in future design discussions.

## Metadata editor and save behavior
- The editor is organized into five sections: Issue, Credits, Story & Content, Technical & Pages, and Notes & Sources.
- ComicVine proposals are staged for review. Each proposed field has an individual checkbox. Unchecking restores the original value; rechecking reapplies the already-loaded proposal without another search.
- Summary HTML is retained as markup and rendered through a sanitizing allowlist. Never render arbitrary unsafe HTML.
- Saving is always an explicit user action. No automatic archive mutation during opening, scanning, searching, or matching.
- CBZ writes are staged, schema/archive validated, and atomically installed. Failed validation must leave the original untouched.
- No backup files are created, per the current product decision.
- Saving metadata for a CBR converts it to CBZ. Validate and install the new CBZ before deleting the source CBR. Do not overwrite an existing same-name CBZ.
- Preserve page payload bytes and archive entry names/order during CBR conversion where the implementation guarantees it.

## Deployment
- Build frontend assets into the single Docker image; FastAPI serves frontend and API.
- Pull request checks do not publish images.
- Main-branch CI publishes the develop tag; manual publish workflow publishes latest, subject to configured Docker Hub credentials.
- A successful image build is not equivalent to verified Docker Hub publication or a successful live deployment.

## Decision maintenance
- Record the date, context, decision, consequences, and superseding decision when changing a rule.
- Do not silently rewrite historical decisions. Mark them superseded and link the replacement.
