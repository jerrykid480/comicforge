export type MigrationInspectionResult = {
  path: string;
  ok: boolean;
  inspection?: {
    repairs_applied?: string[];
    repair_methods?: Array<{ type: string; method: string; priority: string }>;
  };
};

export type AutomaticMigrationSummary = {
  count: number;
  message: string;
  detail: string;
};

const migrationLabels: Record<string, string> = {
  legacy_metadata: "legacy metadata migrated",
  duplicate_comicinfo: "duplicate ComicInfo entries normalized",
};

export function summarizeAutomaticMigrations(
  items: MigrationInspectionResult[],
): AutomaticMigrationSummary | null {
  const migrated = items.filter(
    (item) => item.ok && (item.inspection?.repairs_applied?.length ?? 0) > 0,
  );
  if (!migrated.length) return null;

  const count = migrated.length;
  const detail = migrated.map((item) => {
    const filename = item.path.split(/[\\/]/).pop() || item.path;
    const methods = new Map(
      (item.inspection?.repair_methods ?? []).map((entry) => [entry.type, `${entry.method} (${entry.priority})`]),
    );
    const changes = (item.inspection?.repairs_applied ?? [])
      .map((repair) => {
        const label = migrationLabels[repair] ?? repair;
        const method = methods.get(repair);
        return method ? `${label} (${method})` : label;
      })
      .join(", ");
    return `${filename}: ${changes}`;
  }).join("\n");

  return {
    count,
    message: `Auto Migration completed for ${count} comic(s) during inspection`,
    detail,
  };
}


export function legacyMetadataMigrationMessage(sourceFormats?: string[]): string {
  const formats = sourceFormats?.filter(Boolean) ?? [];
  const formatList = formats.length === 2
    ? `${formats[0]} and ${formats[1]}`
    : formats.length > 2
      ? `${formats.slice(0, -1).join(", ")}, and ${formats[formats.length - 1]}`
      : formats[0];
  const source = formats.length
    ? `Embedded metadata from ${formatList} was moved into the current ComicInfo.xml standard. The metadata was preserved.`
    : "Embedded metadata was moved from its older storage container into the current ComicInfo.xml standard. The metadata was preserved.";
  return formats.includes("MetronInfo")
    ? `${source} The MetronInfo file was retained in the archive.`
    : source;
}
