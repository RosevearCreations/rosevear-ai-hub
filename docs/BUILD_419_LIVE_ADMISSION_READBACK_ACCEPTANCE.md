# Build 419 — Live provider admission and independent committed readback acceptance

Build418 can submit an explicitly authorized field offer to a dedicated
receiver and request a separate auditor readback. Build419 protects the
verified receiver receipt before the readback request. The original-host CLI
requires a new private receipt-checkpoint file for delivery; it reserves the
file before POST, writes the exact signed offer and receipt after signature
validation, flushes and fsyncs it, and only then requests the auditor GET.
If receipt storage fails, stop before contacting the auditor. The separate
final result file is also reserved exclusively. Never overwrite either.

If the receiver committed but the auditor was unavailable or execution
interrupted, use the readback-only mode on the saved checkpoint while the
original signed offer, receipt, enrolled keys, challenge and owner manifest
are still valid. The checkpoint is untrusted until independently verified
again. There is no automatic POST or retry of admission. A missing, partial,
expired, altered or wrong-scope checkpoint fails closed; reconcile it with
the receiver operator rather than issuing another offer. No credential
rotation, new challenge, extended expiry, generic health route or TEST route
fallback is performed.

Only after genuine counterpart deployment and authorization, in the existing
protected original-host environment, use the Build418 CLI with a new
--field-receipt-checkpoint path as well as --field-result-file. For readback
recovery use --resume-field-readback <checkpoint.json> instead of
--deliver-field-offer; supply the same independently obtained expected handoff
digest and receiver challenge and a new --field-result-file. Use a restricted
local directory outside the repository. Do not run these commands with
literal placeholders. Do not expose signed evidence or credentials in chat
or GitHub. No Windows task or service changes are needed for source release.

Live acceptance still requires actual provider-backed identity admission
and a unique durable receiver record, independent protected auditor access
to the exact committed record, and verified real negative/replay tests.
A pinned connection and matching signed readback alone are insufficient.
The report deliberately leaves provider identity, independent receiver
custody, replay ledger, operational field ACK and physical recovery flags
false. Synthetic CI fixtures are not production receipts.

At the Dec 7 2026 19:09 EST protected Primary Master check, the Hub heartbeat
was active, but no current provider identity/exchange, committed trust,
enrollment, TEST ACK or readback receipt existed. Searches of the actual
counterpart source did not locate the dedicated Build416/418 routes, and
the protected app schema catalog did not show a dedicated field custody
table by the searched names. This is an operational dependency, not a
reason to synchronize unrelated source releases or to invent a new endpoint.
No live admission or independent custody certification has been performed.
