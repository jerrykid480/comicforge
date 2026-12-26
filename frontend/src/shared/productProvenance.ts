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
