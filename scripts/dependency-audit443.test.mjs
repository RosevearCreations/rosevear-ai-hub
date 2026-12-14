import assert from "node:assert/strict";
import { test } from "node:test";
import { summarizeAudit443, runtimeBlocked443 } from "./dependency-audit443.mjs";

function report(severity) {
  const counts = { info: 0, low: 0, moderate: 0, high: 0, critical: 0 };
  if (severity) counts[severity] = 1;
  return { metadata: { vulnerabilities: counts }, vulnerabilities: severity
    ? { "example-package": { severity, isDirect: true, fixAvailable: true, via: ["not printed"] } }
    : {} };
}
test("audit detects critical runtime findings without dumping advisory text", () => {
  const summary = summarizeAudit443(report("critical"), 1);
  assert.equal(runtimeBlocked443(summary), true);
  assert.deepEqual(summary.findings, [{ package: "example-package", severity: "critical", direct: true, fix_available: true }]);
  assert.equal(runtimeBlocked443(summarizeAudit443(report("moderate"), 1)), false);
  assert.equal(runtimeBlocked443(summarizeAudit443(report(), 0)), false);
});
test("missing or inconsistent audit evidence never looks clean", () => {
  assert.throws(() => summarizeAudit443({ error: {} }, 1));
  assert.throws(() => summarizeAudit443(report(), 2));
  assert.throws(() => summarizeAudit443(report("critical"), 0));
  assert.throws(() => summarizeAudit443(report(), 1));
});


test("manual-week security correction blocks residual test-stack findings at any severity", async () => {
  const { testStackBlocked444 } = await import("./dependency-audit443.mjs");
  for (const name of ["vitest", "@vitest/mocker", "tinypool"]) {
    assert.equal(testStackBlocked444({ findings: [{ package: name, severity: "moderate" }] }), true);
  }
  assert.equal(testStackBlocked444({ findings: [] }), false);
  assert.equal(testStackBlocked444({ findings: [{ package: "unrelated", severity: "low" }] }), false);
});
