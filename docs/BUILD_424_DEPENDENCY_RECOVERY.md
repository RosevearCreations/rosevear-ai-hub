# Build 424 — End-to-end disaster recovery: dependency export custody

Build 397 remains the primary encrypted Hub database recovery workflow. This
increment adds a separate encrypted artifact for a deliberately exported Home
Assistant backup (.tar), offline VM appliance (.ova), or reviewed configuration
bundle (.zip). Each export is limited to 2 GiB by the existing backup engine.
Larger VM images require another reviewed workflow. No live disk or service is
read automatically, and no key export or credential collection is performed.
An export may itself contain sensitive data: review it privately before approval.
The wrapper uses the existing AES-GCM/scrypt primitives and a distinct fixed
two-member archive contract. It checks source stability, digest, exclusive
publication, authenticates the encrypted artifact, restores bytes into private
temporary scratch, verifies the restored SHA256, and cleans scratch. No paths
from the export are extracted. Existing backup archives remain unchanged.

Use the installed reviewed Python environment on a trusted Windows computer:

    python scripts/hub_dependency_recovery424.py create --repo-root <reviewed-root> --scratch <existing-private-scratch> --archive <new-private-export.hubdependency> --source-export <approved-export> --kind home_assistant_export --exported-at <timezone-aware-export-time>

For the separate recovery computer, copy only the encrypted artifact using the
approved custody procedure, keep the archive digest independently, and run:

    python scripts/hub_dependency_recovery424.py verify --repo-root <reviewed-root> --scratch <existing-private-scratch> --archive <copied-export.hubdependency> --sha256 <independently-retained-digest>

Enter the existing recovery passphrase only in the private local prompt. Do not
put it in chat, arguments or environment variables. No automatic key transfer,
destination selection, VM export, HA restore, service startup, or live overwrite.
The tool records owner-declared export age and measured isolated byte recovery
duration; these are not certified business RPO/RTO or a successful HA/VM boot.
Complete separate supervised restore of the actual Hub database and dependencies
on a recovery computer, verify service and device availability, and record
actual recovery point and full service restoration duration. CI fixtures are
not independent physical custody or operational acceptance.
