// Build 443 — explicit dependency advisory evidence, without automatic upgrades.
import { spawnSync } from "node:child_process";
import { pathToFileURL } from "node:url";

const SEVERITIES = ["info", "low", "moderate", "high", "critical"];

export function summarizeAudit443(report, status) {
  if (![0, 1].includes(status) || !report || report.error ||
      !report.metadata?.vulnerabilities || !report.vulnerabilities ||
      typeof report.vulnerabilities !== "object") {
    throw new Error("npm advisory audit unavailable or invalid");
  }
  const counts = {};
  for (const severity of SEVERITIES) {
    const value = report.metadata.vulnerabilities[severity];
    if (!Number.isSafeInteger(value) || value < 0) throw new Error("Invalid advisory count");
    counts[severity] = value;
  }
  const findings = Object.entries(report.vulnerabilities).map(([name, item]) => {
    if (!/^(?:@[a-z0-9_.-]+\/)?[a-z0-9_.-]+$/i.test(name) ||
        !SEVERITIES.includes(item?.severity)) throw new Error("Invalid advisory package");
    return { package: name, severity: item.severity, direct: item.isDirect === true,
      fix_available: Boolean(item.fixAvailable) };
  });
  if (findings.length !== Object.values(counts).reduce((sum, n) => sum + n, 0) ||
      (status === 0 && findings.length > 0) || (status === 1 && findings.length === 0)) {
    throw new Error("Advisory totals inconsistent with audit exit status");
  }
  return { counts, findings };
}

function readAudit(args) {
  const result = spawnSync("npm", ["audit", "--json", ...args], {
    encoding: "utf8", timeout: 90000, maxBuffer: 4 * 1024 * 1024,
  });
  if (result.error || result.signal) throw new Error("npm advisory audit did not complete");
  let report;
  try { report = JSON.parse(result.stdout); }
  catch { throw new Error("npm advisory audit returned no valid JSON"); }
  return summarizeAudit443(report, result.status);
}

// Manual-week security correction: do not accept remaining known test-stack findings.
export function testStackBlocked444(summary) {
  return summary.findings.some(({ package: name }) =>
    ["vitest", "@vitest/mocker", "tinypool"].includes(name));
}

export function runtimeBlocked443(summary) {
  return summary.counts.high > 0 || summary.counts.critical > 0;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    const all = readAudit([]);
    const runtime = readAudit(["--omit=dev"]);
    console.log(JSON.stringify({ full_dependency_audit: all, runtime_dependency_audit: runtime }, null, 2));
    if (runtimeBlocked443(runtime)) {
      console.error("Build 443 runtime HIGH/CRITICAL advisories require reviewed remediation.");
      process.exitCode = 1;
    } else if (runtimeBlocked443(all) || testStackBlocked444(all)) {
      console.error("Development HIGH/CRITICAL or known test-stack advisories require remediation.");
      process.exitCode = 1;
    }
  } catch (error) {
    console.error("Build 443 dependency audit failed: " + error.message);
    process.exitCode = 1;
  }
}
