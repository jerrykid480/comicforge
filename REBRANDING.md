# Changing the App Name

Want to give the app a different name? You only need to change one file.

## The one file to edit

Open:

`backend/archive_manager/product_identity.py`

Change:

- `PRODUCT_NAME`: the full name shown in the app and written into new ComicInfo metadata.
- `PRODUCT_SHORT_NAME`: the shorter name, if one is defined and you want it changed too.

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
