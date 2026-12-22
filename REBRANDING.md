# Changing the App Name

Want to give the app a different name? Edit one file.

## The file to edit

Open the root-level `branding.json` file and change:

- `product_name`: the full name shown in the app and written into new ComicInfo metadata.
- `product_short_name`: the shorter product name.

Keep both values as non-empty JSON strings. The automated backend test checks that the file is valid JSON, has exactly these two keys, and contains non-empty string values.

Save the file and rebuild/restart the app. The frontend gets its displayed name from the backend automatically.

## Leave these alone

You do **not** need to change these when rebranding:

| Identifier | Current value | Why it stays |
|---|---|---|
| Application ID | `archive-manager` | Stable technical identity |
| Python package | `archive_manager` | Internal code namespace |
| Data folder | `archive-manager` | Keeps settings and cache in a stable location |
| Docker image | `jerrykid480/comicsmith` | Follows the GitHub repository name |

Changing those is a technical migration, not a normal name change.

## One important note

Changing the product name affects new branding and newly generated provenance. Existing ComicInfo Notes are historical records and are not automatically rewritten.

For the full naming rules, see [Identity and Naming](docs/IDENTITY_AND_NAMING.md).
