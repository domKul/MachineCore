import assert from "node:assert/strict";
import test from "node:test";

import { getConnectionSides, resolveMapPosition } from "./project-map-layout.ts";

test("keeps the live dragged position over stale server data", () => {
  assert.deepEqual(
    resolveMapPosition({ x: 420, y: 180 }, { x: 90, y: -40 }, { x: 0, y: 0 }),
    { x: 420, y: 180 },
  );
});

test("uses the saved position for a node that is not in local state yet", () => {
  assert.deepEqual(
    resolveMapPosition(undefined, { x: 90, y: -40 }, { x: 0, y: 0 }),
    { x: 90, y: -40 },
  );
});

test("uses a generated position only for a new unsaved node", () => {
  assert.deepEqual(
    resolveMapPosition(undefined, undefined, { x: 350, y: 0 }),
    { x: 350, y: 0 },
  );
});

test("connects a folder on the right from the source right to target left", () => {
  assert.deepEqual(
    getConnectionSides({ x: 0, y: 0 }, { x: 400, y: 20 }),
    { sourceSide: "right", targetSide: "left" },
  );
});

test("switches connection sides when the target moves to the left", () => {
  assert.deepEqual(
    getConnectionSides({ x: 400, y: 20 }, { x: 0, y: 0 }),
    { sourceSide: "left", targetSide: "right" },
  );
});

test("uses top and bottom handles when nodes are mostly vertical", () => {
  assert.deepEqual(
    getConnectionSides({ x: 0, y: 0 }, { x: 20, y: -400 }),
    { sourceSide: "top", targetSide: "bottom" },
  );
});
