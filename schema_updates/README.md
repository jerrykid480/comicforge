# ComicInfo schema maintenance

- The application validates every newly serialized ComicInfo document against the pinned XSD in backend/comicsmith/schemas/comicinfo/v2.0/.
- manifest.json explicitly selects the production write version.
- The weekly GitHub workflow checks the Anansi Project's stable schema/vX.Y/ComicInfo.xsd paths.
- New stable versions and changes to the currently approved upstream schema are copied into schema_updates/candidates/.
- The monitor generates REPORT.md and proposal.json with element, page-attribute, and enumeration differences plus proposed normalized field names.
- Candidate files are review material only. They are never loaded by the application and never change the approved production write version.
- A maintainer must implement and test model/serializer changes, then explicitly promote an approved XSD and update the manifest.
