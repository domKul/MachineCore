export type MapPoint = { x: number; y: number };
export type ConnectionSide = "left" | "right" | "top" | "bottom";

export function resolveMapPosition(
  current: MapPoint | undefined,
  saved: MapPoint | undefined,
  fallback: MapPoint,
): MapPoint {
  return current ?? saved ?? fallback;
}

export function getConnectionSides(
  source: MapPoint | undefined,
  target: MapPoint | undefined,
): { sourceSide: ConnectionSide; targetSide: ConnectionSide } {
  const deltaX = (target?.x ?? 0) - (source?.x ?? 0);
  const deltaY = (target?.y ?? 0) - (source?.y ?? 0);

  if (Math.abs(deltaX) > Math.abs(deltaY)) {
    return deltaX >= 0
      ? { sourceSide: "right", targetSide: "left" }
      : { sourceSide: "left", targetSide: "right" };
  }

  return deltaY >= 0
    ? { sourceSide: "bottom", targetSide: "top" }
    : { sourceSide: "top", targetSide: "bottom" };
}
