# ComicSmith

ComicSmith is an independent comic book metadata and library management application, built using the proven comic identification and metadata capabilities of the ComicTagger ecosystem with a new user experience.

The goal is to make comic identification, series matching, metadata editing, and batch organization accurate, transparent, and easy to use.

## Project status

**Planning and foundation.** The repository is being established. No application implementation has been added yet.

See [ROADMAP.md](ROADMAP.md) for the development plan, milestones, and current status.

## Product direction

- A modern, responsive web interface.
- A Python backend responsible for comic archive handling, metadata, identification, and external data sources.
- Strong issue-level and series-level search, with separate workflows where their matching needs differ.
- Clear explanations of why a result matched, including title, issue number, year, publisher, volume, existing metadata, and hash or cover evidence where available.
- Safe batch workflows that require review when confidence is low.
- Docker-first deployment, suitable for running as a self-hosted service.

## Guiding principles

1. Accuracy before automation. Do not silently write uncertain metadata.
2. Preserve existing functionality and comic archive compatibility.
3. Make matching evidence visible and understandable.
4. Keep slow network searches asynchronous, cancellable, and visibly progressing.
5. Reuse upstream code only after reviewing its current implementation, license, dependencies, and attribution requirements.
6. Keep the application independent of the upstream ComicTagger user interface.

## Development

Development decisions and milestones are tracked in [ROADMAP.md](ROADMAP.md). The initial architecture is a proposal and will be validated before implementation.
