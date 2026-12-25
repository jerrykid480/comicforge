export type MigrationInspectionResult = {
  path: string;
  ok: boolean;
  inspection?: { repairs_applied?: string[] };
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
    const changes = (item.inspection?.repairs_applied ?? [])
      .map((repair) => migrationLabels[repair] ?? repair)
      .join(", ");
    return `${filename}: ${changes}`;
  }).join("\n");

  return {
    count,
    message: `Auto Migration completed for ${count} comic(s) during inspection`,
    detail,
  };
}
