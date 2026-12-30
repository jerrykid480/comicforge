export type ComicMetadata = Record<string, any> | null;

export type ComicInspection = {
  filename: string;
  archive_type: string;
  valid: boolean;
  entry_count: number;
  page_count: number;
  cover_entry: string | null;
  file_size_bytes: number;
  file_fingerprint?: string;
  metadata_source: string | null;
  filename_derived_fields?: string[];
  metadata_schema_valid?: boolean | null;
  metadata: ComicMetadata;
  pages: string[];
  repair_required?: boolean;
  repair_types?: string[];
  repairs_applied?: string[];
  legacy_metadata_migration?: { migrated: boolean; source_formats?: string[]; removed_formats?: string[] };
  comicinfo_repair?: { removed?: string[]; kept?: string; normalized_path?: string };
};
