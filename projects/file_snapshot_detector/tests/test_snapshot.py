import hashlib
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from file_snapshot_detector import snapshot
from file_snapshot_detector.cli import main
from file_snapshot_detector.snapshot import (
    CHUNK_BYTES,
    Changes,
    capture,
    compare,
    read_manifest,
    write_manifest,
)


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.workspace = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = self.workspace / "files"
        self.root.mkdir()

    def run_cli(self, *args):
        output, error = StringIO(), StringIO()
        with redirect_stdout(output), redirect_stderr(error):
            status = main([str(arg) for arg in args])
        return status, output.getvalue(), error.getvalue()

    def test_nested_files_and_multichunk_digest(self):
        nested = self.root / "nested"
        nested.mkdir()
        contents = b"\xff" * CHUNK_BYTES + b"tail"
        (nested / "café.bin").write_bytes(contents)
        (self.root / ".empty").touch()

        self.assertEqual(capture(self.root), {
            ".empty": hashlib.sha256(b"").hexdigest(),
            "nested/café.bin": hashlib.sha256(contents).hexdigest(),
        })

    def test_manifests_are_identical_for_the_same_files_in_different_roots(self):
        other = self.workspace / "other"
        other.mkdir()
        for root, names in [(self.root, ("b", "a")), (other, ("a", "b"))]:
            for name in names:
                (root / name).write_text(name, encoding="utf-8")
        first, second = self.workspace / "first.json", self.workspace / "second.json"
        write_manifest(first, capture(self.root))
        write_manifest(second, capture(other))
        self.assertEqual(first.read_bytes(), second.read_bytes())
        self.assertEqual(read_manifest(second), capture(self.root))

    def test_timestamp_only_change_is_ignored(self):
        path = self.root / "note.txt"
        path.write_bytes(b"draft")
        before = capture(self.root)
        os.utime(path, (100, 100))
        self.assertEqual(compare(before, capture(self.root)), Changes((), (), ()))

    def test_cli_compares_all_change_types_and_returns_status_one(self):
        before, after = self.workspace / "before.json", self.workspace / "after.json"
        (self.root / "edit.txt").write_bytes(b"one")
        (self.root / "old.txt").write_bytes(b"rename me")
        self.assertEqual(self.run_cli("capture", self.root, before)[0], 0)
        (self.root / "edit.txt").write_bytes(b"two")
        (self.root / "old.txt").rename(self.root / "new.txt")
        self.assertEqual(self.run_cli("capture", self.root, after)[0], 0)
        status, output, error = self.run_cli("compare", before, after)
        self.assertEqual(status, 1)
        self.assertEqual(output.splitlines(), [
            'ADDED "new.txt"', 'REMOVED "old.txt"', 'CHANGED "edit.txt"',
        ])
        self.assertEqual(error, "")
        self.assertEqual(self.run_cli("compare", before, before), (0, "No changes.\n", ""))

    def test_symbolic_links_are_skipped(self):
        target = self.workspace / "target"
        target.mkdir()
        file = target / "note.txt"
        file.write_bytes(b"outside")
        try:
            (self.root / "link.txt").symlink_to(file)
            (self.root / "link-dir").symlink_to(target, target_is_directory=True)
        except (NotImplementedError, OSError) as error:
            self.skipTest(f"Symbolic links unavailable: {error}")
        self.assertEqual(capture(self.root), {})

    def test_capture_rejects_output_inside_tree_or_existing_file(self):
        inside = self.root / "inside.json"
        outside = self.workspace / "existing.json"
        outside.write_bytes(b"keep this")
        status, _, error = self.run_cli("capture", self.root, inside)
        self.assertEqual(status, 2)
        self.assertIn("outside the scanned directory", error)
        self.assertFalse(inside.exists())
        self.assertEqual(self.run_cli("capture", self.root, outside)[0], 2)
        self.assertEqual(outside.read_bytes(), b"keep this")

    def test_capture_rejects_missing_root_without_creating_manifest(self):
        output = self.workspace / "manifest.json"
        self.assertEqual(self.run_cli("capture", self.root / "missing", output)[0], 2)
        self.assertFalse(output.exists())

    def test_capture_rejects_a_file_changed_after_discovery(self):
        path = self.root / "changing.txt"
        path.write_bytes(b"initial")
        output = self.workspace / "manifest.json"
        hash_file = snapshot._hash_file

        def change_then_hash(discovered_path, metadata):
            path.write_bytes(b"new contents")
            return hash_file(discovered_path, metadata)

        with patch.object(snapshot, "_hash_file", side_effect=change_then_hash):
            status, _, error = self.run_cli("capture", self.root, output)
        self.assertEqual(status, 2)
        self.assertIn("File changed", error)
        self.assertFalse(output.exists())

    def test_rejects_invalid_manifest_formats(self):
        manifest = self.workspace / "bad.json"
        digest = "0" * 64
        for contents in [
            "{",
            '{"version":2,"algorithm":"sha256","files":{}}',
            '{"version":true,"algorithm":"sha256","files":{}}',
            '{"version":1,"algorithm":"sha1","files":{}}',
            '{"version":1,"algorithm":"sha256","files":{"a":"short"}}',
            f'{{"version":1,"algorithm":"sha256","files":{{"../x":"{digest}"}}}}',
            f'{{"version":1,"algorithm":"sha256","files":{{"a":"{digest}","a":"{digest}"}}}}',
            "[" * 2000 + "]" * 2000,
        ]:
            with self.subTest(contents=contents):
                manifest.write_text(contents, encoding="utf-8")
                self.assertEqual(self.run_cli("compare", manifest, manifest)[0], 2)
