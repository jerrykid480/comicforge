export type MetadataField = { field: string; label: string; multiline?: boolean };

export const metadataFieldGroups: Record<string, MetadataField[]> = {
  "Issue": [
    { field: "series", label: "Series" }, { field: "issue_number", label: "Issue number" },
    { field: "title", label: "Issue title" }, { field: "volume", label: "Volume" },
    { field: "count", label: "Series issue count" }, { field: "publisher", label: "Publisher" },
    { field: "imprint", label: "Imprint" }, { field: "year", label: "Year" },
    { field: "month", label: "Month" }, { field: "day", label: "Day" },
    { field: "format", label: "Format" }, { field: "language", label: "Language (ISO)" },
    { field: "age_rating", label: "Age rating" }, { field: "alternate_series", label: "Alternate series" },
    { field: "alternate_number", label: "Alternate number" }, { field: "alternate_count", label: "Alternate count" },
  ],
  "Credits": [
    { field: "writer", label: "Writer" }, { field: "penciller", label: "Penciller" },
    { field: "inker", label: "Inker" }, { field: "colorist", label: "Colorist" },
    { field: "letterer", label: "Letterer" }, { field: "cover_artist", label: "Cover artist" },
    { field: "editor", label: "Editor" },
  ],
  "Story & Content": [
    { field: "summary", label: "Summary", multiline: true }, { field: "genre", label: "Genre" },
    { field: "characters", label: "Characters" }, { field: "teams", label: "Teams" },
    { field: "locations", label: "Locations" }, { field: "story_arc", label: "Story arc" },
    { field: "series_group", label: "Series group" }, { field: "main_character_or_team", label: "Main character or team" },
    { field: "review", label: "Review", multiline: true },
  ],
  "Notes & Sources": [
    { field: "notes", label: "Notes", multiline: true }, { field: "web", label: "Web URL" },
    { field: "community_rating", label: "Community rating (0 to 5)" },
  ],
  "Technical & Pages": [
    { field: "black_and_white", label: "Black and white" }, { field: "manga", label: "Manga" },
    { field: "scan_information", label: "Scan information", multiline: true },
  ],
};

export const bulkMetadataFieldGroups = [
  { title: "Issue", fields: metadataFieldGroups["Issue"] },
  { title: "Credits", fields: metadataFieldGroups["Credits"] },
  { title: "Story & Content", fields: metadataFieldGroups["Story & Content"] },
  { title: "Notes & Sources", fields: metadataFieldGroups["Notes & Sources"] },
  { title: "Technical", fields: metadataFieldGroups["Technical & Pages"] },
];

export const formatOptions = [
  "Annual", "Anthology", "Crossover", "Director's Cut", "Graphic Novel", "Hard Cover",
  "Manga", "One-Shot", "Prestige", "Series", "Trade Paperback", "Webcomic",
];
