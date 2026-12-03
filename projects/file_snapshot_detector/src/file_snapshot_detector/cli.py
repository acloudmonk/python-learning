import argparse
import json
import sys
from pathlib import Path

from file_snapshot_detector.snapshot import capture, compare, read_manifest, write_manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Capture and compare file snapshots.")
    commands = parser.add_subparsers(dest="command", required=True)
    snapshot = commands.add_parser("capture", help="write a manifest for a directory")
    snapshot.add_argument("directory", type=Path)
    snapshot.add_argument("manifest", type=Path)
    diff = commands.add_parser("compare", help="compare two saved manifests")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    args = parser.parse_args(argv)

    try:
        if args.command == "capture":
            root = args.directory.resolve(strict=True)
            if not root.is_dir():
                raise ValueError(f"Expected a directory: {args.directory}")
            # Resolve the parent for containment without redirecting the output
            # through a symlink at the destination itself.
            destination = args.manifest.parent.resolve(strict=True) / args.manifest.name
            if destination.is_relative_to(root):
                raise ValueError("Choose a manifest path outside the scanned directory.")
            if destination.exists() or destination.is_symlink():
                raise FileExistsError(f"Manifest already exists: {args.manifest}")
            files = capture(root)
            write_manifest(destination, files)
            print(f"Wrote {args.manifest} ({len(files)} files).")
            return 0

        changes = compare(read_manifest(args.before), read_manifest(args.after))
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2

    if not (changes.added or changes.removed or changes.changed):
        print("No changes.")
        return 0

    for label, paths in [
        ("ADDED", changes.added), ("REMOVED", changes.removed), ("CHANGED", changes.changed)
    ]:
        for path in paths:
            print(f"{label} {json.dumps(path)}")
    return 1
