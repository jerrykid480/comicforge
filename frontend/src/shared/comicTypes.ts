export type ComicMetadata = Record<string, any> | null;

export type ComicInspection = {
  filename: string;
  archive_type: string;
  valid: boolean;
  entry_count: number;
  page_count: number;
  cover_entry: string | null;
  file_size_bytes: number;
  metadata_source: string | null;
  filename_derived_fields?: string[];
  metadata_schema_valid?: boolean | null;
  metadata: ComicMetadata;
  pages: string[];
};
