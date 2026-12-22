"""The YouTube sync must never delete recipes because a fetch went wrong. No network: requests.get is faked."""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import requests

import ingest_youtube

KEY = "test-key-never-printed"


def answer(status, data):
    resp = requests.Response()
    resp.status_code = status
    resp.json = lambda: data
    return resp


def playlist(ids, **more):
    return answer(200, {"items": [{"snippet": {"resourceId": {"videoId": i}}} for i in ids], **more})


def details(ids):
    return answer(200, {"items": [{"id": i, "snippet": {"title": f"Dish {i}"}} for i in ids]})


class DataLossGuard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "youtube"
        self.dir.mkdir()
        for n in range(6):
            (self.dir / f"old-{n}.mdx").write_text(f"---\nyoutubeVideoId: v{n}\n---\n")
        self.before = self.files()

    def files(self):
        return {p.name: p.read_text() for p in self.dir.iterdir()}

    def run_sync(self, *answers, **env):
        """Run main() against the given API answers; returns (exit code, output)."""
        out = io.StringIO()
        env = {"YOUTUBE_PLAYLIST_URL": "PLtest", "YOUTUBE_API_KEY": KEY, "SYNC_MAX_REMOVALS": "", **env}
        with (
            mock.patch.dict(os.environ, env),
            mock.patch.object(ingest_youtube, "RECIPES_DIR", self.dir),
            mock.patch.object(ingest_youtube, "IMAGES_DIR", self.dir.parent / "images"),
            mock.patch.object(requests, "get", side_effect=answers),
            contextlib.redirect_stdout(out),
        ):
            try:
                ingest_youtube.main()
                code = 0
            except SystemExit as e:
                code = e.code
        self.assertNotIn(KEY, out.getvalue())
        return code, out.getvalue()

    def test_failed_fetch_leaves_the_folder_untouched(self):
        many = [f"v{n}" for n in range(60)]
        cases = {
            "bad key": [answer(400, {"error": {"errors": [{"reason": "badRequest"}]}})],
            "no connection": [requests.ConnectionError(f"https://example.test/?key={KEY}")],
            "second page fails": [playlist(["v0", "new"], nextPageToken="p2"), answer(500, None)],
            "second details batch fails": [playlist(many), details(many[:50]), answer(403, {})],
            "empty playlist": [playlist([])],
        }
        for name, answers in cases.items():
            with self.subTest(name):
                code, _ = self.run_sync(*answers)
                self.assertEqual(code, 1)
                self.assertEqual(self.files(), self.before)

    def test_too_many_removals_refuses_the_run_and_lists_them(self):
        code, out = self.run_sync(playlist(["v0", "v1", "new"]), details(["v0", "v1", "new"]))
        self.assertEqual(code, 1)
        self.assertEqual(self.files(), self.before)
        for n in (2, 3, 4, 5):
            self.assertIn(f"old-{n} (v{n})", out)

    def test_the_owner_can_raise_the_limit(self):
        code, _ = self.run_sync(playlist(["v0", "v1"]), details(["v0", "v1"]), SYNC_MAX_REMOVALS="4")
        self.assertEqual(code, 0)
        self.assertEqual(set(self.files()), {"old-0.mdx", "old-1.mdx"})

    def test_control_adds_removes_and_keeps_a_video_without_details(self):
        # v0 is private (listed, no details): kept. v3, v4 and v5 left the playlist: removed.
        code, _ = self.run_sync(playlist(["v0", "v1", "v2", "new"]), details(["v1", "v2", "new"]))
        self.assertEqual(code, 0)
        self.assertEqual(set(self.files()), {"old-0.mdx", "old-1.mdx", "old-2.mdx", "dish-new.mdx"})


if __name__ == "__main__":
    unittest.main()
