# Archive test fixtures

## CBZ fixtures
- `comicforge-test.cbz` is an original synthetic CBZ with three PNG pages and embedded ComicInfo metadata.
- `malformed-test.cbz` is a ZIP container with no comic pages or ComicInfo metadata.

## RAR5 fixture
- `rar5-multiple-files.cbr` is a genuine RAR5 archive used to exercise RAR5 header parsing and multi-entry enumeration.
- It contains four generic 4 KiB binary test members, not comic page images. It is intentionally a format/parser fixture, not a full comic-content fixture.
- The archive bytes are taken from libarchive's test suite, file `libarchive/test/test_read_format_rar5_multiple_files.rar.uu`, in the libarchive project. The upstream project license and source are available at https://github.com/libarchive/libarchive.

The RAR5 test checks the RAR5 signature, archive recognition, entry enumeration, and empty-page behavior. A separate RAR5 archive containing synthetic PNG pages and ComicInfo metadata would be needed to test RAR5 member extraction and comic metadata parsing end-to-end.
