export const MAJOR_COMIC_PUBLISHERS = [
  "DC Comics",
  "Marvel Comics",
  "Image Comics",
  "Dark Horse Comics",
  "IDW Publishing",
  "BOOM! Studios",
  "Dynamite Entertainment",
  "Valiant Comics",
  "Archie Comics",
  "Oni Press",
  "Fantagraphics",
  "AfterShock Comics",
  "AWA Studios",
  "Rebellion",
  "Humanoids",
  "Europe Comics",
  "Delcourt",
  "Urban Comics",
  "Glénat",
  "Panini Comics",
  "Kodansha",
  "Shogakukan",
  "Shueisha",
] as const;

const MAJOR_PUBLISHER_ALIASES: Record<string, string[]> = {
  "dc comics": ["dc", "dc comics"],
  "marvel comics": ["marvel"],
  "image comics": ["image"],
  "dark horse comics": ["dark horse"],
  "idw publishing": ["idw"],
  "boom! studios": ["boom", "boom! studios"],
  "dynamite entertainment": ["dynamite"],
  "valiant comics": ["valiant"],
  "archie comics": ["archie"],
  "oni press": ["oni"],
  "fantagraphics": ["fantagraphics"],
  "aftershock comics": ["aftershock"],
  "awa studios": ["awa"],
  "rebellion": ["rebellion", "2000 ad", "2000ad"],
  "humanoids": ["humanoids"],
  "europe comics": ["europe comics"],
  "delcourt": ["delcourt"],
  "urban comics": ["urban comics"],
  "glénat": ["glénat", "glenat"],
  "panini comics": ["panini"],
  "kodansha": ["kodansha"],
  "shogakukan": ["shogakukan"],
  "shueisha": ["shueisha"],
};

export function isMajorComicPublisher(publisher: unknown): boolean {
  const name = String(
    publisher && typeof publisher === "object" && "name" in publisher
      ? (publisher as { name?: unknown }).name ?? ""
      : publisher ?? "",
  ).trim().toLocaleLowerCase();
  if (!name) return false;
  return Object.values(MAJOR_PUBLISHER_ALIASES).some((aliases) =>
    aliases.some((alias) => name === alias || name.includes(alias)),
  );
}
