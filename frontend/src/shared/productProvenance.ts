function formatProviderTimestamp(date = new Date()) {
  const pad = (value: number) => String(value).padStart(2, "0");
  return date.getFullYear() + "-" + pad(date.getMonth() + 1) + "-" + pad(date.getDate()) + " " + pad(date.getHours()) + ":" + pad(date.getMinutes()) + ":" + pad(date.getSeconds());
}

function escapeRegExp(value: string) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

export function normalizeProductNotes(notes: unknown, productName: string): string {
  const escapedName = escapeRegExp(productName);
  const ownRecord = new RegExp(
    `(\\b(?:Tagged\\s+(?:with|by|metadata)|Scraped\\s+(?:with|by|metadata))\\s+(?:with\\s+|by\\s+)?${escapedName})(?:\\s+\\S+)?(\\s+using\\s+info\\s+from\\s+Comic\\s*Vine\\s+on\\s+)\\d{4}-\\d{2}-\\d{2}\\s+\\d{2}:\\d{2}:\\d{2}`,
    "gi",
  );
  return String(notes ?? "").replace(ownRecord, "$1<version>$2<timestamp>");
}

export function replaceGeneratedProductNotes(notes: string, productName: string, provenance: string): string {
  const escapedName = escapeRegExp(productName);
  const generated = new RegExp(
    `Tagged\\s+with\\s+${escapedName}\\s+\\S+\\s+using\\s+info\\s+from\\s+Comic\\s+Vine\\s+on\\s+\\d{4}-\\d{2}-\\d{2}\\s+\\d{2}:\\d{2}:\\d{2}\\.\\s+\\[Volume ID\\s+\\d+\\]\\s+\\[Issue ID\\s+\\d+\\]\\s+\\[ComicInfo Schema v[^\\]]+\\]`,
    "i",
  );
  if (generated.test(notes)) return notes.replace(generated, provenance).trim();
  return [notes.trim(), provenance].filter(Boolean).join("\\n");
}

export function buildProductNotes(productName: string, issueId: number, volumeId: number, appVersion: string, schemaVersion: string) {
  return "Tagged with " + productName + " " + appVersion + " using info from Comic Vine on " + formatProviderTimestamp() + ". [Volume ID " + volumeId + "] [Issue ID " + issueId + "] [ComicInfo Schema v" + schemaVersion + "]";
}
