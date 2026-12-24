# ComicForge CBZ test fixtures

These archives are original synthetic test data, not scans of a published comic.

- `comicforge-test.cbz`: valid CBZ containing three PNG pages and an embedded `ComicInfo.xml`.
- `malformed-test.cbz`: valid ZIP container with no comic pages or ComicInfo metadata, for negative-path coverage.

Expected valid fixture values: archive type `cbz`, page count `3`, series `ComicForge Test Series`, issue number `1`, title `Fixture Issue 001`.
