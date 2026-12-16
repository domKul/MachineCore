import assert from "node:assert/strict";
import test from "node:test";
import { scannedPartPath, warehousePartPath, warehouseReturnPath } from "./warehouse-qr.ts";

const id = "550e8400-e29b-41d4-a716-446655440000";
const path = `/app/warehouse/parts/${id}`;
const origin = "https://machinecore.example";

test("generates stable part paths and accepts same-origin QR links or IDs", () => {
  assert.equal(warehousePartPath(id.toUpperCase()), path);
  assert.equal(scannedPartPath(origin + path, origin), path);
  assert.equal(scannedPartPath(id, origin), path);
  assert.equal(warehouseReturnPath(path + "/"), path);
});

test("rejects foreign links, malformed IDs and unsafe return paths", () => {
  for (const value of ["https://evil.example" + path, origin + path + "?next=evil", "//evil.example", "not-an-id", origin + "/app/account"]) {
    assert.equal(scannedPartPath(value, origin), null);
  }
  for (const value of ["//evil.example", "/app/account", path + "?x=1", "/app/warehouse/parts/123"]) {
    assert.equal(warehouseReturnPath(value), null);
  }
});
