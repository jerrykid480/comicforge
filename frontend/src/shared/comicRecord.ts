import type { ComicInspection } from "./comicTypes";
import { normalizeProductNotes } from "./productProvenance";

export type ComicRecord = {
  id: string;
  path: string;
  inspection: Omit<ComicInspection, "metadata">;
  originalMetadata: Record<string, unknown>;
  metadata: Record<string, unknown>;
  seriesYear: string | null;
  replacementCover: File | null;
};

export type ComicRecordComparison = Pick<
  ComicRecord,
  "originalMetadata" | "metadata" | "seriesYear" | "replacementCover"
>;

export type ComicMetadataEdit = {
  updates: Record<string, unknown>;
  seriesYear?: string | null;
  replacementCover?: File | null;
};

export type ComicFieldStatus = "unchanged" | "new" | "replaced";

export type ComicRecordChangeDetail = {
  field: string;
  label: string;
  originalValue: unknown;
  currentValue: unknown;
  source: string;
  xmlTag: string | null;
  writtenToXml: boolean | null;
  reason: string;
  tabIndicator: string | null;
};

export type ComicRecordChangeDiagnostics = {
  fields: ComicRecordChangeDetail[];
  seriesYear: { originalValue: unknown; currentValue: string | null } | null;
  replacementCover: boolean;
};

function cloneValue<T>(value: T): T {
  if (Array.isArray(value)) return value.map((item) => cloneValue(item)) as T;
  if (value && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value as Record<string, unknown>).map(([key, item]) => [key, cloneValue(item)]),
    ) as T;
  }
  return value;
}

let fallbackComicRecordIdCounter = 0;

/**
 * Generate a stable per-record identifier without requiring the browser's
 * secure-context-only crypto.randomUUID() API.
 */
function createComicRecordId(): string {
  const cryptoApi = globalThis.crypto;
  if (typeof cryptoApi?.randomUUID === "function") return cryptoApi.randomUUID();

  if (typeof cryptoApi?.getRandomValues === "function") {
    const bytes = cryptoApi.getRandomValues(new Uint8Array(16));
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    const hex = Array.from(bytes, (value) => value.toString(16).padStart(2, "0")).join("");
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
  }

  fallbackComicRecordIdCounter += 1;
  return `comic-${Date.now().toString(36)}-${fallbackComicRecordIdCounter.toString(36)}-${Math.random().toString(36).slice(2)}`;
}

function isEmpty(value: unknown): boolean {
  return value === null || value === undefined || (typeof value === "string" && !value.trim());
}

function valuesEqual(field: string, left: unknown, right: unknown, productName: string): boolean {
  if (field === "notes") {
    return normalizeProductNotes(left, productName) === normalizeProductNotes(right, productName);
  }
  if (isEmpty(left) && isEmpty(right)) return true;
  if (Object.is(left, right)) return true;
  if (Array.isArray(left) || Array.isArray(right)) {
    if (!Array.isArray(left) || !Array.isArray(right) || left.length !== right.length) return false;
    return left.every((value, index) => valuesEqual("", value, right[index], productName));
  }
  if (left && right && typeof left === "object" && typeof right === "object") {
    const leftEntries = Object.entries(left as Record<string, unknown>).sort(([a], [b]) => a.localeCompare(b));
    const rightEntries = Object.entries(right as Record<string, unknown>).sort(([a], [b]) => a.localeCompare(b));
    if (leftEntries.length !== rightEntries.length) return false;
    return leftEntries.every(([key, value], index) =>
      key === rightEntries[index][0] && valuesEqual(key, value, rightEntries[index][1], productName));
  }
  return false;
}

export function createComicRecord(
  path: string,
  inspection: ComicInspection,
  id: string = createComicRecordId(),
): ComicRecord {
  const { metadata: inspectedMetadata, ...inspectionContext } = inspection;
  const metadata = cloneValue((inspectedMetadata ?? {}) as Record<string, unknown>);
  const originalMetadata = cloneValue(metadata);
  const filenameFields = new Set(
    inspection.filename_derived_fields?.length
      ? inspection.filename_derived_fields
      : (inspection.metadata_source === "Filename" ? Object.keys(metadata) : []),
  );
  for (const field of filenameFields) originalMetadata[field] = null;
  return {
    id,
    path,
    inspection: { ...inspectionContext, pages: [] },
    originalMetadata,
    metadata,
    seriesYear: metadata.series_year == null ? null : String(metadata.series_year),
    replacementCover: null,
  };
}

export function rebaseComicRecord(
  record: ComicRecord,
  path: string,
  inspection: ComicInspection,
): ComicRecord {
  return createComicRecord(path, inspection, record.id);
}

export function applyComicEdit(record: ComicRecord, change: ComicMetadataEdit): ComicRecord {
  const metadata = { ...record.metadata };
  for (const [field, value] of Object.entries(change.updates)) {
    metadata[field] = cloneValue(value);
  }
  return {
    ...record,
    metadata,
    seriesYear: change.seriesYear === undefined ? record.seriesYear : change.seriesYear,
    replacementCover: change.replacementCover === undefined ? record.replacementCover : change.replacementCover,
  };
}

export function comicMetadataValuesEqual(
  field: string,
  left: unknown,
  right: unknown,
  productName = "ComicForge",
): boolean {
  return valuesEqual(field, left, right, productName);
}

export function getComicFieldStatus(
  record: ComicRecordComparison,
  field: string,
  productName = "ComicForge",
): ComicFieldStatus {
  const original = record.originalMetadata[field];
  const current = record.metadata[field];
  if (valuesEqual(field, original, current, productName)) return "unchanged";
  return isEmpty(original) && !isEmpty(current) ? "new" : "replaced";
}

export function getComicRecordChangeDiagnostics(
  record: ComicRecord & ComicRecordComparison,
  fields: Array<{ field: string; label?: string; xml_tag?: string; read_only_extension?: boolean; editable?: boolean; group?: string }>,
  productName = "ComicForge",
): ComicRecordChangeDiagnostics {
  const filenameFields = new Set(record.inspection.filename_derived_fields ?? []);
  const definitions = new Map(fields.map((field) => [field.field, field]));
  const names = new Set([...Object.keys(record.originalMetadata), ...Object.keys(record.metadata)]);
  names.delete("series_year");
  const changedFields: ComicRecordChangeDetail[] = [];

  for (const field of names) {
    const originalValue = record.originalMetadata[field];
    const currentValue = record.metadata[field];
    if (valuesEqual(field, originalValue, currentValue, productName)) continue;
    const definition = definitions.get(field);
    const filenameDerived = filenameFields.has(field);
    const tabIndicator = field === "pages"
      ? "Technical & Pages"
      : definition?.editable
        ? field === "official_series"
          ? "Issue"
          : ["black_and_white", "manga", "scan_information"].includes(field)
            ? "Technical & Pages"
            : definition.group ?? null
        : null;
    const xmlTag = field === "pages" ? "Page" : definition?.xml_tag ?? null;
    const writtenToXml = field === "pages"
      ? true
      : definition
        ? Boolean(xmlTag && !definition.read_only_extension)
        : null;
    changedFields.push({
      field,
      label: field === "pages" ? "Pages" : definition?.label ?? field,
      originalValue,
      currentValue,
      source: filenameDerived ? "Filename parsing" : record.inspection.metadata_source ?? "Source not recorded",
      xmlTag,
      writtenToXml,
      reason: filenameDerived
        ? "This value was parsed from the filename. Its comparison baseline was initialized as empty, so it is immediately treated as new data."
        : "The current record value differs from the inspected comparison baseline.",
      tabIndicator,
    });
  }

  const originalSeriesYear = record.originalMetadata.series_year == null
    ? null
    : String(record.originalMetadata.series_year);
  const seriesYear = originalSeriesYear === record.seriesYear
    ? null
    : { originalValue: originalSeriesYear, currentValue: record.seriesYear };

  return {
    fields: changedFields.sort((left, right) => left.field.localeCompare(right.field)),
    seriesYear,
    replacementCover: Boolean(record.replacementCover),
  };
}

export function hasComicRecordChanges(record: ComicRecordComparison, productName = "ComicForge"): boolean {
  const originalSeriesYear = record.originalMetadata.series_year == null ? null : String(record.originalMetadata.series_year);
  if (originalSeriesYear !== record.seriesYear) return true;
  const fields = new Set([...Object.keys(record.originalMetadata), ...Object.keys(record.metadata)]);
  for (const field of fields) {
    if (!valuesEqual(field, record.originalMetadata[field], record.metadata[field], productName)) return true;
  }
  return Boolean(record.replacementCover);
}

export function buildComicSavePayload(
  record: ComicRecord,
  fields: Array<{ field: string; read_only_extension?: boolean }>,
): Record<string, unknown> {
  const updates = Object.fromEntries(
    fields
      .filter((field) => !field.read_only_extension)
      .map(({ field }) => [field, record.metadata[field] ?? null]),
  );
  updates.pages = Array.isArray(record.metadata.pages) ? cloneValue(record.metadata.pages) : null;
  return updates;
}

export function updateComicRecordPath(record: ComicRecord, path: string): ComicRecord {
  return record.path === path ? record : { ...record, path };
}
