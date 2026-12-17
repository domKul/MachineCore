const numberPattern = /^[1-9][0-9]{9}$/;
const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const partPathPattern = /^\/app\/warehouse\/parts\/([^/]+)\/?$/i;

export function warehousePartPath(id: string): string | null {
  return numberPattern.test(id) || uuidPattern.test(id)
    ? `/app/warehouse/parts/${id.toLowerCase()}`
    : null;
}

export function warehouseReturnPath(value: string | null): string | null {
  if (!value) return null;
  const match = partPathPattern.exec(value);
  return match ? warehousePartPath(match[1]) : null;
}

export function scannedPartPath(value: string, origin: string): string | null {
  const text = value.trim();
  const idPath = warehousePartPath(text);
  if (idPath) return idPath;
  try {
    const url = new URL(text);
    if (url.origin !== origin || url.username || url.password || url.search || url.hash) return null;
    return warehouseReturnPath(url.pathname);
  } catch {
    return null;
  }
}
