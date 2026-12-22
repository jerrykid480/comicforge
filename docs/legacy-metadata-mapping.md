# Legacy comic metadata migration mappings

ComicSmith's legacy readers normalize source data into the same field names used
by the ComicInfo editor. The shared `update_comicinfo_xml` serializer remains
the only writer, and its pinned target is ComicInfo schema **2.0**
(`COMICINFO_SCHEMA_VERSION` in `comicinfo_schema.py`).

## Source mappings

| Source | Source field | ComicInfo 2.0 field | Notes |
|---|---|---|---|
| ComicBookInfo | `series` | `Series` | |
| ComicBookInfo | `title` | `Title` | |
| ComicBookInfo | `issue` | `Number` | |
| ComicBookInfo | `numberOfIssues` | `Count` | |
| ComicBookInfo | `volume` | `Volume` | |
| ComicBookInfo | `publisher` | `Publisher` | |
| ComicBookInfo | `publicationYear/Month/Day` | `Year/Month/Day` | Valid numeric components only |
| ComicBookInfo | `genre` | `Genre` | |
| ComicBookInfo | `language` | `LanguageISO` | Known names and codes normalized to ISO 639-2 |
| ComicBookInfo | `rating` | `CommunityRating` | Only integer values from 0 through 5 |
| ComicBookInfo | `comments` | `Summary` | |
| ComicBookInfo | `credits[].person/role` | Creator role fields | Recognized writer, penciller, inker, colorist, letterer, cover artist, editor roles |
| CoMet | `title/series/issue/volume` | `Title/Series/Number/Volume` | |
| CoMet | `publisher/date/description/pages` | `Publisher/Year-Month-Day/Summary/PageCount` | Date components parsed independently |
| CoMet | `genre/character` | `Genre/Characters` | Repeated values are deduplicated and comma-joined |
| CoMet | `writer/penciller/inker/colorist/letterer/editor` | Matching creator fields | Repeated values are deduplicated and comma-joined |
| CoMet | `language/format` | `LanguageISO/Format` | Language normalized where known |
| CoMet | `rating` | `AgeRating` | Only recognized labels with a safe v2.0 equivalent |
| MetronInfo | `Series/Name`, `Number`, `CoverDate` | `Series/Number/Year-Month-Day` | |
| MetronInfo | `Publisher/Name/Imprint`, `Summary`, `PageCount` | `Publisher/Imprint/Summary/PageCount` | |
| MetronInfo | `Genres`, `Characters`, `Teams`, `Locations`, `Arcs` | Matching ComicInfo fields | Recognized list entries only |
| MetronInfo | `Credits/Credit/Creator/Roles/Role` | Matching creator role fields | Recognized roles only |
| MetronInfo | `AgeRating`, `CommunityRating/AverageRating` | `AgeRating/CommunityRating` | Only valid ComicInfo values |
| ACBF | `book-title` | `Title` | |
| ACBF | `sequence@title/sequence@volume` | `Series/Volume` | |
| ACBF | `annotation` | `Summary` | Text content flattened |
| ACBF | `genre` | `Genre` | |
| ACBF | `author@activity` | Matching creator role fields | Writer, artist/penciller, inker, colorist, letterer, cover artist, editor |
| ACBF | `publish-info/publisher` | `Publisher` | |
| ACBF | `publish-info/publish-date` | `Year/Month/Day` | Accepts year, year-month, or full date |
| ACBF | `content-rating` | `AgeRating` | Only recognized values are mapped |
| ACBF | `languages/*@lang` | `LanguageISO` | First recognized language |

## Deliberately discarded

Fields without a semantically appropriate ComicInfo 2.0 destination are
discarded. MetronInfo itself is retained in the archive after importing its
supported fields, keeping it available to future tools and ComicSmith versions.
Examples include ComicBookInfo country and tags, CoMet price,
rights, identifier, reading direction and cover image references, and ACBF
keywords, database references, reading direction, text layers, page/frame
structure, and embedded binary data. ACBF archive members are removed entirely
as explicitly requested.

## Merge and safety rules

1. Existing ComicInfo values take precedence.
2. Missing fields are filled from ComicBookInfo, then MetronInfo, then CoMet, then ACBF.
3. Recognized multi-value creator and category fields are merged without
   case-insensitive duplicates.
4. The generated document is written through the existing ComicInfo 2.0
   serializer and validated against the repository-pinned XSD.
5. A staged CBZ is CRC-checked and inspected before atomic replacement.
   Recognized ComicBookInfo, CoMet, and ACBF metadata are removed only in that
   validated staged archive. MetronInfo.xml is deliberately preserved.
6. If migration fails, the source archive remains unchanged.

## Current operational scope

Automatic migration runs during mapped CBZ inspection. Uploaded inspections
are read-only, and CBR archives are not rewritten because the current RAR
library is read-only. Extending migration to CBR requires an explicit safe
conversion policy or a RAR-writing implementation.
