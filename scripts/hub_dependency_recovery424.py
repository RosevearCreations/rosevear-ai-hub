"""Owner-supervised dependency export encryption and isolated recovery rehearsal."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
import tempfile
from pathlib import Path

from hub_private_backup import secure_folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["create", "verify"])
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--source-export", type=Path)
    parser.add_argument("--kind")
    parser.add_argument("--exported-at")
    parser.add_argument("--sha256")
    args = parser.parse_args()
    if os.name != "nt" or not sys.stdin.isatty():
        raise RuntimeError("HOLD_PRIVATE_WINDOWS_CONSOLE")
    root = args.repo_root.resolve(strict=True)
    sys.path.insert(0, str(root / "server/src"))
    from rosevear_ai_hub.backup_custody397 import plain_path
    from rosevear_ai_hub.dependency_recovery424 import create_dependency, verify_dependency

    parent = plain_path(args.scratch, directory=True)
    if parent.is_relative_to(root) or root.is_relative_to(parent):
        raise RuntimeError("HOLD_SCRATCH_OUTSIDE_LIVE_ROOT")
    if args.action == "create":
        if not (args.source_export and args.kind and args.exported_at):
            raise RuntimeError("HOLD_EXPLICIT_EXPORT_INPUT")
        source = plain_path(args.source_export)
        if source.is_relative_to(root):
            raise RuntimeError("HOLD_EXPORT_OUTSIDE_LIVE_ROOT")
        if plain_path(args.archive.parent, directory=True).is_relative_to(root):
            raise RuntimeError("HOLD_ARCHIVE_OUTSIDE_LIVE_ROOT")
        print("Review the exported contents and custody destination privately.")
        print("No live VM disk, credential file, or service will be read automatically.")
        if input("Type APPROVED to encrypt this separately reviewed export: ") != "APPROVED":
            raise RuntimeError("HOLD_APPROVAL")
    elif not args.sha256:
        raise RuntimeError("HOLD_INDEPENDENT_DIGEST")
    secret = getpass.getpass("Recovery passphrase (private local console): ").encode()
    with tempfile.TemporaryDirectory(dir=parent, prefix="hub424-") as temp:
        secure_folder(Path(temp))
        if args.action == "create":
            result = create_dependency(
                args.source_export,
                args.archive,
                secret,
                Path(temp),
                kind=args.kind,
                exported_at=args.exported_at,
                approved=True,
            )
        else:
            result = verify_dependency(args.archive, secret, Path(temp), args.sha256)
    result["outer_scratch_cleanup_verified"] = not Path(temp).exists()
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("DEPENDENCY424_HOLD: " + type(error).__name__, file=sys.stderr)
        raise SystemExit(1) from None
