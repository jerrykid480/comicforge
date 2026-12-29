# ComicForge responsive app demo

## Download the interactive demo

**[Download ComicForge responsive demo (single HTML file)](https://github.com/jerrykid480/comicforge/raw/refs/heads/main/mockups/site/index.html)**

Save the file, then open it in Chrome, Edge, Firefox, or Safari. It runs locally in the browser. No installation or web hosting is required.

The demo is self-contained in `index.html`. CSS, JavaScript, fictional sample data, and responsive layouts are included in that one file.

## Intended workflow and layout

- **Edit is the starting workspace.** There is no separate Home or Library workspace.
- **Identify is linked to Edit.** It opens in the context of one selected comic and returns a pending sample proposal to Edit. Accepting a sample match does not write to an archive.
- **The file list is persistent on wide screens** and becomes a slide-out drawer on narrow screens. Open files and Open dir use the same mapped-directory sample picker. Edit selects one comic; Auto Run, Bulk Edit, Rename, and Move support multi-selection. Batch workspaces include Select All and Clear Selection, with a 500-comic selection cap.
- **Edit and Bulk Edit use five metadata groups.** Issue, Credits, Story & Content, Notes & Sources, and Technical & Pages are represented in the demo. Production's Bulk Edit obtains its own group definitions from the backend metadata contract and omits read-only/non-bulk fields.
- **Auto Run and Identify use two workspace panels.** The demo represents the Current Comic/Activity and Identification Review compositions, including narrow-screen panel switching. Their API-backed workflows remain simulated.
- **Rename and Move** show sample filename/destination workflows. Their real production validation, settings persistence, archive operations, and path synchronization are not performed by the demo.
- **Activity Center** is a header-level destination, not a main workspace.

## Demo interactions

The HTML provides local interactions for metadata tabs and per-comic draft fields, rich-text Summary, page metadata, cover replacement staging with local image preview, image decoding/type/size checks and drag-and-drop, Official Series Edit/Copy, field-level Identify proposals, two-panel candidate/review flow with active-comic-specific sample series and issue catalogs, stylized cover placeholders (not real cover art), grid/list and filtering, nested sample file selection, 100-result file-list pages, inspected status labels, responsive file drawer, keyboard file navigation, Bulk Edit field selection/blank-clear confirmation/per-comic progress, Auto Run mode configuration and simulated processing/retry, Rename format and filename editing with local sample filename updates, Move remembered/nested destinations with confirmation and sample result rows, and Activity Center operation filters, per-comic Auto Run outcome counts/filters, expandable operation details, simulated active-job progress bars, and elapsed/finished durations.

These are prototype interactions only. The file list and all comic data are fictional and fixed in the HTML. The demo does not call ComicForge APIs, open or inspect real archives, perform ComicVine searches, save metadata, start background Auto Run jobs, rename real files, move real files, or persist settings. Rename and Move can update the fictional in-page sample state to demonstrate their result views. All progress, validation, and results shown for those operations are local simulations. Buttons representing production operations must be understood as demonstrations, not successful real operations.


### Reference cover artwork

The Identify sample now displays real reference covers where an exact sample match is available: Batman #404, Uncanny X-Men #141, Astonishing X-Men #1, Saga Volume One, The Sandman #1, and Daredevil #227. These images are loaded from their original external image hosts, not bundled with the HTML. An internet connection is required, and hosts may block hotlinking. If an image cannot load, the card falls back to its labelled typographic placeholder. Other candidate records intentionally keep placeholders rather than showing unrelated cover art.

Image source pages:
- Batman #404: [DC Comics](https://www.dc.com/characters/batman)
- Uncanny X-Men #141: [HipComic listing](https://www.hipcomic.com/listing/the-x-men-141-1981-gd-vg-signed-by-chris-claremont/15650634)
- Astonishing X-Men #1: [MyComicShop listing](https://www.mycomicshop.com/search?TID=519041)
- Saga Volume One: [Saga cover reference](https://getwallpapers.com/collection/saga-comic-wallpaper)
- The Sandman #1: [Bloody Disgusting cover feature](https://bloody-disgusting.com/news/3251470/visions-of-horror-dave-mckeans-cover-for-the-sandman-1/)
- Daredevil #227: [Comicmaniacs cover feature](https://comicmaniacsgr.blogspot.com/2018/10/daredevil-born-again-frank-miller.html)

## Production parity status

The demo has not yet been verified as production-parity. The current comparison and outstanding gaps are tracked in [WORKSPACE_PARITY_AUDIT.md](WORKSPACE_PARITY_AUDIT.md). Production React components, controllers, API contracts, and project decisions remain authoritative for behavior.

## Responsive principles

1. One semantic interface and component model serves wide and narrow layouts.
2. Edit and Identify remain a connected single-comic workflow.
3. The comic list remains visible beside the workspace on wide screens and slides out on narrow screens.
4. Edit uses single selection; Auto Run, Bulk Edit, Rename, and Move use multi-selection.
5. Auto Run and Identify preserve their production two-panel compositions, with narrow-screen panel navigation. The single-panel workspaces do not add unnecessary panel navigation.
6. The demo must remain honest about operations that are simulated rather than connected to production services.
