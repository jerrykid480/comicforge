function formatProviderTimestamp(date = new Date()) {
  const pad = (value: number) => String(value).padStart(2, "0");
  return date.getFullYear() + "-" + pad(date.getMonth() + 1) + "-" + pad(date.getDate()) + " " + pad(date.getHours()) + ":" + pad(date.getMinutes()) + ":" + pad(date.getSeconds());
}

export function buildProductNotes(productName: string, issueId: number, volumeId: number, appVersion: string, schemaVersion: string) {
  return "Tagged with " + productName + " " + appVersion + " using info from Comic Vine on " + formatProviderTimestamp() + ". [Volume ID " + volumeId + "] [Issue ID " + issueId + "] [ComicInfo Schema v" + schemaVersion + "]";
}
