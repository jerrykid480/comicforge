# ComicSmith Known Issues, Risks, and Verification Gaps

This is the current defect and uncertainty register. A checked implementation task is not proof of live compatibility. Update this file when an issue is found, fixed, or verified.

## High priority

### ComicInfo round-trip preservation
- **Status:** Known limitation.
- The current writer targets the approved ComicInfo v2.0 model and does not guarantee round-trip preservation of unknown XML elements, root attributes, draft-only extensions, or unsupported attributes.
- This can remove metadata that ComicSmith does not understand when a user saves a comic.
- Before broad use, decide whether to preserve unknown XML safely, warn before discarding it, or provide a loss report. Add fixtures with unfamiliar fields and attributes.
- Do not claim full metadata preservation until this is resolved and tested.

### Real archive compatibility in Docker
- **Status:** Verification outstanding.
- Synthetic tests and CI image builds do not establish compatibility with real RAR3/RAR5, encrypted, multi-volume, or unusual comic archives.
- Run representative real CBZ and CBR samples through the actual Docker image. Keep copyrighted samples local and out of the repository.
- Verify cover preview, page order, metadata read, conversion, CRC/integrity, and failure recovery.

### End-to-end deployment
- **Status:** Verification outstanding.
- Confirm Docker Hub credentials, successful image publication, Compose startup, mapped-folder permissions, and live UI-to-API communication.
- Distinguish CI image build success from a published image and from a running, usable deployment.

## Medium priority

### ComicVine live behavior
- **Status:** Automated logic exists; configured-key live verification remains outstanding.
- Test the current issue-list filter, parent-volume validation, saved-ID resolution, pagination, variants, one-shots, collected editions, and large volumes against live ComicVine responses.
- In particular, retain a regression case for Absolute Batman: Beyond Ark M.
- API key currently comes from container environment configuration. User-facing credential/settings management remains future work.

### Schema-driven editor coverage
- **Status:** Partially implemented, not fully dynamic.
- The normalized model and editor explicitly map supported ComicInfo v2.0 fields. A future schema field will not automatically appear in the UI merely because the XSD changes.
- Maintain a field coverage audit between XSD, parser, normalized model, serializer, API, and UI. Add a schema update review checklist.

### Provider usage history
- **Status:** Partial.
- Request/cache/retry/rate-limit counters are process-lifetime values and reset on application restart. Durable usage history remains future work.

### Automated cover matching
- **Status:** Not implemented.
- Cover candidates are reviewed visually. Automated image similarity scoring and calibrated confidence are not available. Evidence scores must not be presented as probabilities.

## Lower priority / planned
- Batch identification, scraping, and review are not complete.
- User-facing ComicVine API credential management is not complete.
- Real-world browser interaction and responsive behavior should be verified in the running Docker image.
- RAR3, RAR5, encrypted, and multi-volume support must be described according to tested behavior, not assumed from file extension alone.

## Verification language
Use precise status labels:
- **Implemented:** code exists.
- **CI verified:** relevant automated checks passed.
- **Live verified:** tested against the actual external provider/service.
- **Runtime verified:** tested in the built/running Docker deployment.
- **Real-fixture verified:** tested against representative real archives.
