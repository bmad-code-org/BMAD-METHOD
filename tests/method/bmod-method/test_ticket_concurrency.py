"""Process-level ticket transactions and atomic-publication regression coverage."""

import argparse
import errno
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from test_tickets import CONFIG_UTILS, FRONTMATTER, SCRIPT, TreeCase, load_tickets


class ConcurrentTickets(TreeCase):
    def setUp(self):
        super().setUp()
        self.root = self.root.resolve()
        self.epic = self.epic.resolve()
        self.mod = load_tickets()
        self.env = dict(os.environ, HOME=str(self.root), LOCALAPPDATA=str(self.root), XDG_STATE_HOME=str(self.root))
        self.installed = self.root / "_bmad/method/scripts/tickets.py"
        self.installed.parent.mkdir(parents=True)
        shutil.copy2(SCRIPT, self.installed)
        shutil.copy2(FRONTMATTER, self.installed.with_name("frontmatter.py"))
        self.addCleanup(patch.stopall)
        patch.object(self.mod, "lock_directory", return_value=self.root / "locks").start()

    def command(self, *args, stdin=None, root=None):
        return subprocess.run(
            [sys.executable, str(self.installed), "--project-root", str(root or self.root), *map(str, args)],
            input=stdin,
            capture_output=True,
            encoding="utf-8",
            env=self.env,
            timeout=45,
        )

    def add_many(self, roots):
        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(
                pool.map(
                    lambda i: self.command(
                        "add",
                        self.epic,
                        stdin=json.dumps({"type": "story", "title": f"t{i}"}),
                        root=roots[i % len(roots)],
                    ),
                    range(12),
                )
            )
        for result in results:
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len({json.loads(r.stdout)["id"] for r in results}), 12)
        import tomllib

        entries = tomllib.loads((self.epic / "tickets/tickets.toml").read_text())["entry"]
        self.assertEqual({e["title"] for e in entries}, {f"t{i}" for i in range(12)})
        return entries

    def test_real_worktrees_share_store_and_keep_additions_and_notes(self):
        # A commit hook exports Git paths/configuration belonging to the real checkout.
        git_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        git_env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

        def git(*args):
            r = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True, env=git_env)
            self.assertEqual(r.returncode, 0, r.stderr)

        git("init")
        git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "--allow-empty",
            "-m",
            "test: fixture",
        )
        shutil.copy2(CONFIG_UTILS, self.root / "_bmad/scripts/config_utils.py")
        (self.root / "_bmad/config.toml").write_text(f'[core]\noutput_folder = "{self.root.as_posix()}/out"\n')
        with tempfile.TemporaryDirectory() as other:
            worktrees = [Path(other) / "one", Path(other) / "two"]
            for i, wt in enumerate(worktrees):
                git("worktree", "add", "-b", f"worker-{i}", str(wt))
                shutil.copytree(self.root / "_bmad", wt / "_bmad")
                self.assertEqual(self.mod.tickets_root(wt).resolve(), self.root / "out")
            entries = self.add_many(worktrees)
            with ThreadPoolExecutor(max_workers=12) as pool:
                results = list(
                    pool.map(
                        lambda i: self.command("note", self.epic, entries[i]["id"], f"note-{i}", root=worktrees[i % 2]),
                        range(12),
                    )
                )
            for r in results:
                self.assertEqual(r.returncode, 0, r.stderr)
            text = (self.epic / "tickets/tickets.toml").read_text()
            for i in range(12):
                self.assertIn(f'"note-{i}"', text)
            for wt in worktrees:
                git("worktree", "remove", "--force", str(wt))

    def test_invalid_additions_do_not_erase_successes(self):
        def add(i):
            item = {"type": "story", "title": f"t{i}"}
            if i % 2:
                item["after"] = [999]
            return self.command("add", self.epic, stdin=json.dumps(item))

        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(add, range(12)))
        for i, r in enumerate(results):
            self.assertEqual(r.returncode, i % 2, r.stderr)
        import tomllib

        rows = tomllib.loads((self.epic / "tickets/tickets.toml").read_text())["entry"]
        self.assertEqual({r["title"] for r in rows}, {f"t{i}" for i in range(0, 12, 2)})

    def test_timeout_and_release(self):
        # A second descriptor cannot take the same lock, and a failed acquisition releases nothing it did not own.
        with self.mod.store_locks([self.root]):
            with self.assertRaisesRegex(self.mod.TicketError, "timed out"):
                with self.mod.store_locks([self.root], timeout=0):
                    self.fail("acquired occupied lock")
        with self.mod.store_locks([self.root], timeout=0):
            pass

    def test_reader_waits_for_writer_and_stalled_stdin_does_not_lock(self):
        # Match the CLI's platform state location without touching the user's locks.
        with patch.object(
            self.mod,
            "lock_directory",
            return_value=(
                self.root
                / ("bmad/ticket-locks" if sys.platform != "darwin" else "Library/Application Support/bmad/ticket-locks")
            ),
        ):
            with self.mod.store_locks([self.mod.physical_store(self.epic)]):
                reader = subprocess.Popen(
                    [sys.executable, str(self.installed), "--project-root", str(self.root), "next", str(self.epic)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    env=self.env,
                )
                try:
                    with self.assertRaises(subprocess.TimeoutExpired):
                        reader.communicate(timeout=0.4)
                finally:
                    # Release first; completion below proves the wait was the lock.
                    pass
            out, err = reader.communicate(timeout=10)
            self.assertEqual(reader.returncode, 0, err)
            self.assertIn(b"ready_to_start", out)
        pending = subprocess.Popen(
            [sys.executable, str(self.installed), "--project-root", str(self.root), "add", str(self.epic)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=self.env,
        )
        try:
            r = self.command("add", self.epic, stdin='{"type":"story","title":"other"}')
            self.assertEqual(r.returncode, 0, r.stderr)
            out, err = pending.communicate(b'{"type":"story","title":"pending"}', timeout=10)
            self.assertEqual(pending.returncode, 0, err)
            self.assertEqual(json.loads(out)["id"], 2)
        finally:
            if pending.poll() is None:
                pending.kill()
                pending.communicate()

    def test_path_identity_and_non_path_arguments(self):
        args = argparse.Namespace(
            func=self.mod.cmd_note,
            dir=str(self.epic),
            ref="1",
            text="/another/project/message",
            project_root=str(self.root),
            no_workspace=False,
        )
        self.assertEqual(self.mod.command_stores(args), {self.root / "out"})
        self.assertEqual(self.mod.physical_store(self.epic / "tickets"), self.root / "out")

    def test_cross_store_move_rollback_and_lock_order(self):
        self.assertEqual(self.command("add", self.epic, stdin='{"type":"story","title":"source"}').returncode, 0)
        dest = self.root / "other-store/epic-dest"
        dest.mkdir(parents=True)
        (dest / "epic-dest.md").write_text("---\ntype: epic\n---\n", encoding="utf-8")
        args = argparse.Namespace(
            func=self.mod.cmd_move,
            src=str(self.epic),
            to=str(dest),
            ref="1",
            project_root=str(self.root),
            no_workspace=False,
        )
        stores = self.mod.command_stores(args)
        self.assertEqual(stores, {self.root / "out", self.root / "other-store"})
        before = (self.epic / "tickets/tickets.toml").read_bytes()
        original = self.mod.write_atomic

        def fail_destination(path, data, **kwargs):
            if path == dest / "tickets/tickets.toml":
                raise OSError(errno.EIO, "injected destination failure")
            return original(path, data, **kwargs)

        with self.mod.store_locks(stores), patch.object(self.mod, "write_atomic", side_effect=fail_destination):
            with self.assertRaisesRegex(self.mod.TicketError, "nothing was moved"):
                self.mod.cmd_move(args)
        self.assertEqual((self.epic / "tickets/tickets.toml").read_bytes(), before)
        self.assertFalse((dest / "tickets/tickets.toml").exists())
        result = self.command("move", self.epic, "1", dest)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["id"], 1)
        # Opposite orders are normalized before acquisition.
        with self.mod.store_locks(reversed(sorted(stores)), timeout=0):
            pass

    def test_opposite_cross_store_moves_complete_without_lost_entries(self):
        dest = self.root / "other-store/epic-dest"
        dest.mkdir(parents=True)
        (dest / "epic-dest.md").write_text("---\ntype: epic\n---\n", encoding="utf-8")
        for folder, title in ((self.epic, "source"), (dest, "destination")):
            r = self.command("add", folder, stdin=json.dumps({"type": "story", "title": title}))
            self.assertEqual(r.returncode, 0, r.stderr)
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(self.command, "move", src, "1", target)
                for src, target in ((self.epic, dest), (dest, self.epic))
            ]
            for future in futures:
                r = future.result()
                self.assertEqual(r.returncode, 0, r.stderr)
        import tomllib

        for folder, title in ((self.epic, "destination"), (dest, "source")):
            rows = tomllib.loads((folder / "tickets/tickets.toml").read_text())["entry"]
            self.assertEqual([row["title"] for row in rows], [title])

    def test_case_aliases_share_lock_on_case_insensitive_volumes(self):
        store = self.root / "out"
        alias = self.root / "OUT"
        if not alias.exists() or not alias.samefile(store):
            self.skipTest("case-sensitive volume")
        with self.mod.store_locks([store]):
            with self.assertRaisesRegex(self.mod.TicketError, "timed out"):
                with self.mod.store_locks([alias], timeout=0):
                    pass

    @unittest.skipIf(os.name == "nt", "POSIX fault injection; Windows requires native CI")
    def test_lock_error_is_not_retried_and_process_death_releases_lock(self):
        import fcntl

        with patch.object(fcntl, "flock", side_effect=OSError(errno.EINVAL, "injected")) as lock:
            with self.assertRaises(OSError):
                with self.mod.store_locks([self.root]):
                    pass
            self.assertEqual(lock.call_count, 1)
        code = (
            "import importlib.util,sys; from pathlib import Path; "
            "s=importlib.util.spec_from_file_location('tk',sys.argv[1]); "
            "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); "
            "m.lock_directory=lambda:Path(sys.argv[2]); "
            "c=m.store_locks([Path(sys.argv[3])]); c.__enter__(); "
            "print('locked',flush=True); sys.stdin.read()"
        )
        child = subprocess.Popen(
            [sys.executable, "-c", code, str(SCRIPT), str(self.root / "locks"), str(self.root)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            self.assertEqual(child.stdout.readline(), b"locked\n")
            with self.assertRaisesRegex(self.mod.TicketError, "timed out"):
                with self.mod.store_locks([self.root], timeout=0):
                    pass
        finally:
            child.kill()
            child.communicate(timeout=10)
        with self.mod.store_locks([self.root], timeout=0):
            pass

    def test_atomic_failure_create_modes_long_names_and_symlink(self):
        path = self.root / ("x" * 239)
        path.write_bytes(b"old")
        path.chmod(0o600)
        self.mod.write_atomic(path, b"new")
        self.assertEqual(path.read_bytes(), b"new")
        if os.name != "nt":
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        with patch.object(self.mod.os, "replace", side_effect=OSError(errno.EIO, "injected")):
            with self.assertRaises(OSError):
                self.mod.write_atomic(path, b"bad")
        self.assertEqual(path.read_bytes(), b"new")
        self.assertFalse(list(self.root.glob(".tk-*")))
        with self.assertRaises(FileExistsError):
            self.mod.write_atomic(path, b"overwrite", create=True)
        self.assertEqual(path.read_bytes(), b"new")
        fresh = self.root / "fresh"
        self.mod.write_atomic(fresh, b"complete", create=True)
        self.assertEqual(fresh.read_bytes(), b"complete")
        if os.name != "nt":
            link = self.root / "link"
            link.symlink_to(path)
            with self.assertRaisesRegex(self.mod.TicketError, "symlink"):
                self.mod.write_atomic(link, b"bad")
            self.assertTrue(link.is_symlink())
            self.assertEqual(path.read_bytes(), b"new")


if __name__ == "__main__":
    unittest.main()
