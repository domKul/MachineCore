import assert from "node:assert/strict";
import test from "node:test";
import { loginRoute } from "./login-route.ts";

test("offers mode selection only on mobile after login or initial password change", () => {
  assert.equal(loginRoute(false, true), "/app/mode");
  assert.equal(loginRoute(false, false), "/app");
});

test("mandatory password change takes priority on every device", () => {
  for (const mobile of [true, false]) assert.equal(loginRoute(true, mobile), "/app/account");
});
