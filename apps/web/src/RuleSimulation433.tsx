import { useEffect, useRef, useState, type FormEvent } from "react";
import { simulateRule433, type AutomationRule, type RuleSimulationReport433 } from "./api";

const examples = {
  state: { event: { type: "state", entity_id: "binary_sensor.example", old_state: "off", new_state: "on" },
    states: {}, assume_cooldown_active: false, assume_duplicate_event: false },
  mqtt: { event: { type: "mqtt", topic: "example/sensor", payload: "on" }, states: {},
    assume_cooldown_active: false, assume_duplicate_event: false },
  frigate: { event: { type: "frigate", camera: "example", label: "person", score: 0.8 }, states: {},
    assume_cooldown_active: false, assume_duplicate_event: false },
};
export function RuleSimulation433({ rules }: { rules: AutomationRule[] }) {
  const [selected, setSelected] = useState("");
  const [fixture, setFixture] = useState(JSON.stringify(examples.state, null, 2));
  const [result, setResult] = useState<RuleSimulationReport433 | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  function invalidate() { request.current?.abort(); setBusy(false); setResult(null); setMessage(""); }
  async function simulate(e: FormEvent) {
    e.preventDefault();
    if (!selected || busy || fixture.length > 20000) return;
    const controller = new AbortController(); request.current = controller;
    setBusy(true); setResult(null); setMessage("");
    try {
      const next = await simulateRule433(Number(selected), JSON.parse(fixture), controller.signal);
      if (!controller.signal.aborted) setResult(next);
    } catch { if (!controller.signal.aborted) setMessage("Simulation rejected. Check the fixture, saved rule and owner/admin permissions."); }
    finally { if (!controller.signal.aborted) setBusy(false); }
  }
  return <section className="panel" aria-label="Offline rule simulation">
    <h2>Rule simulation &amp; reliability</h2>
    <p>Owner/admin only. Enter synthetic trigger and state fixtures, not real credentials or private messages.
      Simulation never dispatches actions, changes rules, sends notifications or creates an execution run.</p>
    <form className="automation-form" onSubmit={e => void simulate(e)}>
      <label>Saved rule to simulate<select value={selected} onChange={e => { invalidate(); setSelected(e.target.value); }}>
        <option value="">Choose saved rule</option>
        {rules.map(rule => <option key={rule.id} value={rule.id}>{rule.name}</option>)}
      </select></label>
      <div>{(Object.keys(examples) as (keyof typeof examples)[]).map(kind =>
        <button key={kind} type="button" onClick={() => { invalidate(); setFixture(JSON.stringify(examples[kind], null, 2)); }}>
          {kind} fixture
        </button>)}</div>
      <label>Synthetic event and states (JSON)<textarea rows={12} maxLength={20000} value={fixture}
        onChange={e => { invalidate(); setFixture(e.target.value); }} /></label>
      <button type="submit" disabled={!selected || busy}>Simulate without execution</button>
    </form>
    {result && <div>
      <p>Hypothetical result: {result.outcome.replaceAll("_", " ")} · 0 actions executed</p>
      <p>Trigger {result.trigger_matched ? "matched" : "not matched"} · Conditions {result.conditions_matched ? "matched" : "not matched"} · Missing states: {result.missing_condition_states}</p>
      <p>Rule fingerprint: {result.rule_hash.slice(0, 12)} (at simulation time)</p>
      <ul>{result.blockers.map(b => <li key={b}>{b.replaceAll("_", " ")}</li>)}</ul>
      <h3>Static action dependency checks</h3><ul>{result.actions.map(a =>
        <li key={a.index}>{a.tool_key} · {a.check.replaceAll("_", " ")}</li>)}</ul>
      <h3>Actual execution history — latest ten runs</h3>
      {result.actual_recent_runs.length === 0 ? <p>No recorded runs for this rule.</p> :
        <ul>{result.actual_recent_runs.map(run => <li key={run.id}>{run.status} · {run.started_at}{run.failure_kind ? " · " + run.failure_kind : ""}</li>)}</ul>}
      <small>Static checks use the saved tool registry and allowlist plus supplied synthetic states.
        They do not prove live availability, safe operation, actual cooldown or deduplication.
        No automatic replay. Refresh and simulate again after rule changes.</small>
    </div>}
    {message && <p role="status">{message}</p>}
  </section>;
}
