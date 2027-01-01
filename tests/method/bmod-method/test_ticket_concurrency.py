"""Process-level ticket transactions and atomic-publication regression coverage."""

import argparse
import errno
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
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
        self.env = dict(
            os.environ,
            HOME=str(self.root),
            USERPROFILE=str(self.root),
            LOCALAPPDATA=str(self.root),
            XDG_STATE_HOME=str(self.root),
        )
        self.installed = self.root / "_bmad/method/scripts/tickets.py"
        self.installed.parent.mkdir(parents=True)
        shutil.copy2(SCRIPT, self.installed)
        shutil.copy2(FRONTMATTER, self.installed.with_name("frontmatter.py"))
        shutil.copy2(CONFIG_UTILS, self.root / "_bmad/scripts/config_utils.py")

    def command(self, *args, stdin=None, root=None):
        root = root or self.root
        script = root / "_bmad/method/scripts/tickets.py"
        return subprocess.run(
            [sys.executable, str(script), "--project-root", str(root), *map(str, args)],
            cwd=root,
            input=stdin,
            capture_output=True,
            encoding="utf-8",
            timeout=45,
            env=dict(
                os.environ, HOME=str(root), USERPROFILE=str(root), LOCALAPPDATA=str(root), XDG_STATE_HOME=str(root)
            ),
        )

    def add_many(self, roots):
        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(
                pool.map(
                    lambda i: self.command(
                        "add",
                        self.epic if i % 2 else self.epic.name,
                        stdin=json.dumps({"type": "story", "title": f"t{i}"}),
                        root=roots[i % len(roots)],
                    ),
                    range(12),
                )
            )
        for result in results:
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len({json.loads(r.stdout)["id"] for r in results}), 12)

        entries = tomllib.loads((self.epic / "tickets/tickets.toml").read_text())["entry"]
        self.assertEqual(
            {e["id"]: e["title"] for e in entries}, {json.loads(r.stdout)["id"]: f"t{i}" for i, r in enumerate(results)}
        )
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
                        lambda i: self.command(
                            "note",
                            self.epic.name if i % 2 else self.epic,
                            entries[i]["id"],
                            f"note-{i}",
                            root=worktrees[i % 2],
                        ),
                        range(12),
                    )
                )
            for r in results:
                self.assertEqual(r.returncode, 0, r.stderr)
            rows = tomllib.loads((self.epic / "tickets/tickets.toml").read_text())["entry"]
            self.assertEqual(
                {r["id"]: r["notes"] for r in rows}, {r["id"]: [f"note-{i}"] for i, r in enumerate(entries)}
            )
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

        rows = tomllib.loads((self.epic / "tickets/tickets.toml").read_text())["entry"]
        self.assertEqual({r["title"] for r in rows}, {f"t{i}" for i in range(0, 12, 2)})

    def assert_contended(self, store, alias):
        # Windows mutexes are reentrant on the owning thread.
        def contender():
            with self.mod.store_locks([alias], timeout=0):
                self.fail("acquired occupied lock")

        with self.mod.store_locks([store]), ThreadPoolExecutor(1) as pool:
            with self.assertRaisesRegex(self.mod.TicketError, "timed out"):
                pool.submit(contender).result()
        with self.mod.store_locks([alias], timeout=0):
            pass

    def test_timeout_and_release(self):
        self.assert_contended(self.root, self.root)

    def waiting_reader(self, *args):
        # The child has different HOME, XDG_STATE_HOME and LOCALAPPDATA from its parent.
        # Signal the first actual contention retry, even on a slow CI worker.
        probe = """
import runpy, sys, time
sys.argv.pop(0)
sleep = time.sleep
def waiting(seconds):
    print("waiting", flush=True)
    time.sleep = sleep
    sleep(seconds)
time.sleep = waiting
runpy.run_path(sys.argv[0],run_name="__main__")
"""
        return subprocess.Popen(
            [sys.executable, "-c", probe, str(self.installed), "--project-root", str(self.root), *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=self.env,
        )

    def test_reader_waits_for_writer_and_reads_committed_tree(self):
        with self.mod.store_locks([self.mod.physical_store(self.epic)]):
            reader = self.waiting_reader("next", str(self.epic))
            signal = reader.stdout.readline().strip()
            (self.epic / "tickets").mkdir()
            (self.epic / "tickets/tickets.toml").write_text(
                '[[entry]]\nid=1\ntype="story"\ntitle="committed"\n', encoding="utf-8"
            )
        with reader:
            out, err = reader.communicate(timeout=10)
            self.assertEqual(reader.returncode, 0, err)
            self.assertEqual(signal, b"waiting", err)
            self.assertEqual(json.loads(out)["ready_to_start"][0]["title"], "committed")

    def test_context_waits_for_ticket_and_result_to_be_published_together(self):
        (self.root / "_bmad/config.toml").write_text('[core]\noutput_folder="out"\n')
        story = self.epic / "tickets/story-moved.md"
        story.parent.mkdir()
        result = story.with_name("story-moved-result.md")
        with self.mod.store_locks([self.mod.physical_store(self.epic)]):
            story.write_text("# Moved")
            reader = self.waiting_reader("context", story.relative_to(self.root / "out").as_posix())
            signal = reader.stdout.readline().strip()
            result.write_text("# Complete")
        with reader:
            out, err = reader.communicate(timeout=10)
            self.assertEqual(reader.returncode, 0, err)
            self.assertEqual(signal, b"waiting", err)
            self.assertEqual(json.loads(out)["records"][0]["result"], str(result))

    def test_stalled_stdin_does_not_lock(self):
        probe = """
import runpy, sys
sys.argv.pop(0)
read = sys.stdin.read
def waiting():
    print("waiting", flush=True)
    return read()
sys.stdin.read = waiting
runpy.run_path(sys.argv[0],run_name="__main__")
"""
        pending = subprocess.Popen(
            [sys.executable, "-c", probe, str(self.installed), "--project-root", str(self.root), "add", str(self.epic)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=self.env,
        )
        try:
            self.assertEqual(pending.stdout.readline().strip(), b"waiting")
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
        store = self.root / "epic-client/out"
        self.assertEqual(self.mod.physical_store(store / "initiative-demo/tickets/epic-a"), store)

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

    def test_add_io_failure_restores_original(self):
        args = argparse.Namespace(dir=str(self.epic), input_data={"type": "story", "title": "new"})
        with patch.object(self.mod, "load_tree", side_effect=[self.mod.load_tree(self.epic), OSError("validation")]):
            with self.assertRaisesRegex(self.mod.TicketError, "nothing was added"):
                self.mod.cmd_add(args)
        self.assertFalse((self.epic / "tickets").exists())

    def test_move_keeps_last_copy_if_source_restore_fails(self):
        dest = self.add_epic("epic-dest").resolve()
        self.assertEqual(self.command("add", self.epic, stdin='{"type":"story","title":"unique"}').returncode, 0)
        self.assertEqual(self.command("pull", self.epic, "1").returncode, 0)
        source = self.epic / "tickets/story-unique.md"
        source.chmod(0o600)
        target = dest / "tickets" / source.name
        args = argparse.Namespace(src=str(self.epic), to=str(dest), ref="1", project_root=str(self.root))
        write = self.mod.write_atomic

        def fail_restore(path, *a, **kw):
            if path == source:
                raise OSError("source full")
            return write(path, *a, **kw)

        original = source.read_bytes()

        def fail_validation():
            return patch.object(
                self.mod,
                "load_tree",
                side_effect=[self.mod.load_tree(self.epic), self.mod.load_tree(dest), OSError("validation")],
            )

        with fail_validation(), self.assertRaisesRegex(self.mod.TicketError, "nothing was moved"):
            self.mod.cmd_move(args)
        self.assertEqual(source.read_bytes(), original)
        self.assertFalse(target.exists())
        if os.name == "posix":
            self.assertEqual(source.stat().st_mode & 0o777, 0o600)
        with fail_validation(), patch.object(self.mod, "write_atomic", side_effect=fail_restore):
            with self.assertRaisesRegex(self.mod.TicketError, "rollback incomplete"):
                self.mod.cmd_move(args)
        self.assertFalse(source.exists())
        self.assertIn("unique", target.read_text(encoding="utf-8"))
        if os.name == "posix":
            self.assertEqual(target.stat().st_mode & 0o777, 0o600)

    def test_read_only_move_keeps_source(self):
        dest = self.add_epic("epic-dest")
        self.assertEqual(self.command("add", self.epic, stdin='{"type":"story","title":"source"}').returncode, 0)
        self.assertEqual(self.command("pull", self.epic, "1").returncode, 0)
        leaf = self.epic / "tickets/story-source.md"
        leaf.chmod(0o444)
        if os.name == "posix" and os.access(leaf, os.W_OK):
            self.skipTest("privileged user can write read-only files")
        r = self.command("move", self.epic, "1", dest)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertTrue(leaf.exists())
        self.assertFalse((dest / "tickets").exists())

    @unittest.skipUnless(os.name == "posix", "symlink fixture")
    def test_move_refusal_does_not_unlink_dangling_breakdown(self):
        dest = self.add_epic("epic-dest")
        link = dest / "tickets/tickets.toml"
        link.parent.mkdir()
        link.symlink_to("absent")
        self.assertEqual(self.command("add", self.epic, stdin='{"type":"story","title":"source"}').returncode, 0)
        r = self.command("move", self.epic, "1", dest)
        self.assertIn("symlink", r.stderr)
        self.assertTrue(link.is_symlink())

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

        for folder, title in ((self.epic, "destination"), (dest, "source")):
            rows = tomllib.loads((folder / "tickets/tickets.toml").read_text())["entry"]
            self.assertEqual([row["title"] for row in rows], [title])

    def test_case_aliases_share_lock_on_case_insensitive_volumes(self):
        store = self.root / "out"
        alias = self.root / "OUT"
        if not alias.exists() or not alias.samefile(store):
            self.skipTest("case-sensitive volume")
        (self.epic / "tickets").mkdir()
        child = self.epic / "TICKETS"
        self.assertEqual(self.mod.physical_store(child), store)
        added = self.command("add", child, stdin='{"type":"story","title":"alias"}')
        self.assertEqual(added.returncode, 0, added.stderr)
        self.assertEqual(json.loads(added.stdout)["folder"], self.epic.name)
        self.assert_contended(store, alias)

    @unittest.skipIf(os.name == "nt", "POSIX fault injection; Windows requires native CI")
    def test_lock_error_is_not_retried(self):
        import fcntl

        with patch.object(fcntl, "flock", side_effect=OSError(errno.EINVAL, "injected")) as lock:
            with self.assertRaises(OSError):
                with self.mod.store_locks([self.root]):
                    pass
            self.assertEqual(lock.call_count, 1)

    def test_process_death_releases_lock(self):
        code = (
            "import importlib.util,sys; from pathlib import Path; "
            "s=importlib.util.spec_from_file_location('tk',sys.argv[1]); "
            "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); "
            "c=m.store_locks([Path(sys.argv[2])]); c.__enter__(); "
            "print('locked',flush=True); sys.stdin.read()"
        )
        child = subprocess.Popen(
            [sys.executable, "-c", code, str(SCRIPT), str(self.root)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            self.assertEqual(child.stdout.readline().strip(), b"locked")
            with self.assertRaisesRegex(self.mod.TicketError, "timed out"):
                with self.mod.store_locks([self.root], timeout=0):
                    pass
        finally:
            child.kill()
            child.communicate(timeout=10)
        with self.mod.store_locks([self.root], timeout=0):
            pass

    def test_mirror_refuses_repo_before_stdin(self):
        with subprocess.Popen(
            [sys.executable, str(self.installed), "mirror", str(self.epic)],
            cwd=self.root,
            stdin=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ) as proc:
            try:
                self.assertEqual(proc.wait(timeout=5), 2)
            finally:
                if proc.poll() is None:
                    proc.kill()
        self.assertEqual(self.command("mirror", self.epic, stdin="").returncode, 2)

    def test_body_cannot_switch_stores_when_path_appears(self):
        leaf = self.root / "other/backlog/story-late.md"
        leaf.parent.mkdir(parents=True)
        args = argparse.Namespace(
            func=self.mod.cmd_body, ref=str(leaf), dir=str(self.epic), project_root=str(self.root)
        )
        stores = self.mod.command_stores(args)
        leaf.write_text("---\ntype: story\ntitle: Late\n---\n# Late\n", encoding="utf-8")
        with self.mod.store_locks(stores), self.assertRaises(self.mod.TicketError):
            self.mod.cmd_body(args)
        self.assertEqual(self.command("body", leaf).returncode, 0)

    def test_cleanup_failure_does_not_hide_publication_or_failure(self):
        path = self.root / "receipt.md"
        with patch.object(Path, "unlink", side_effect=PermissionError("cleanup failed")):
            self.mod.write_atomic(path, b"published", create=True)
            with self.assertRaises(FileExistsError):
                self.mod.write_atomic(path, b"unpublished", create=True)
        self.assertEqual(path.read_bytes(), b"published")

    @unittest.skipUnless(os.name == "posix", "POSIX mode and ownership")
    def test_read_only_ticket_stays_unchanged(self):
        path = self.root / "protected"
        path.write_bytes(b"initial")
        path.chmod(0o444)
        if os.access(path, os.W_OK):
            self.skipTest("privileged user can write read-only files")
        with self.assertRaises(PermissionError):
            self.mod.write_atomic(path, b"changed")
        self.assertEqual(path.read_bytes(), b"initial")

    @unittest.skipUnless(os.name == "posix", "POSIX group membership")
    def test_group_is_preserved_or_replacement_fails_closed(self):
        path = self.root / "shared"
        path.write_bytes(b"initial")
        group = next((g for g in os.getgroups() if g != path.stat().st_gid), None)
        if group is None:
            self.skipTest("no alternate group")
        os.chown(path, -1, group)
        path.chmod(0o640)
        with (
            patch.object(os, "fchown", side_effect=PermissionError("cannot preserve group")),
            self.assertRaises(PermissionError),
        ):
            self.mod.write_atomic(path, b"failed")
        self.assertEqual(path.read_bytes(), b"initial")
        self.mod.write_atomic(path, b"updated")
        self.assertEqual(
            (path.stat().st_uid, path.stat().st_gid, path.stat().st_mode & 0o777), (os.getuid(), group, 0o640)
        )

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
