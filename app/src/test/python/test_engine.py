"""
Unit tests for HYPEX Downloader Python Engine
"""
import unittest
import sys
import os

sys.path.insert(0, os.path.abspath("app/src/main/python"))

from downloader.formats import FormatManager
from downloader.cancellation import CancellationController
from downloader.cookies import CookieManager
from downloader.errors import classify_error
from downloader.playlists import PlaylistExtractor
from downloader.engine import HypexEngine


class TestHypexEngine(unittest.TestCase):
    def test_cancellation(self):
        controller = CancellationController()
        controller.request_cancellation("task_123")
        self.assertTrue(controller.is_cancelled("task_123"))
        self.assertFalse(controller.is_cancelled("task_456"))
        controller.clear("task_123")
        self.assertFalse(controller.is_cancelled("task_123"))

    def test_format_selector_generation(self):
        self.assertEqual(FormatManager.build_format_selector("Best Quality"), "best[ext=mp4]/best")
        self.assertIn("1080", FormatManager.build_format_selector("1080p MP4"))
        self.assertIn("720", FormatManager.build_format_selector("720p Balanced"))
        self.assertIn("480", FormatManager.build_format_selector("Data Saver"))
        self.assertIn("bestaudio", FormatManager.build_format_selector("Audio MP3"))

    def test_secure_yt_dlp_defaults(self):
        engine = HypexEngine('/tmp/hypex_engine_test')
        options = engine._build_options()
        self.assertFalse(options['nocheckcertificate'])
        self.assertFalse(options['ignoreerrors'])
        self.assertEqual(options['concurrent_fragment_downloads'], 2)

    def test_extraction_does_not_apply_download_format(self):
        engine = HypexEngine('/tmp/hypex_engine_test')
        options = engine._build_options(is_extract_only=True)
        self.assertTrue(options['skip_download'])
        self.assertNotIn('format', options)

    def test_native_merge_splits_pair_selector(self):
        engine = HypexEngine('/tmp/hypex_engine_test')
        needs_merge, pair = engine._requires_native_merge(
            None, "https://example.com/video", "bestvideo+bestaudio/best"
        )
        self.assertTrue(needs_merge)
        self.assertEqual(pair, [
            "bestvideo[ext=mp4][vcodec^=avc1]/bestvideo[vcodec^=avc1]",
            "bestaudio[ext=m4a][acodec^=mp4a]/bestaudio[acodec^=mp4a]"
        ])

    def test_native_merge_detects_selected_video_only_format(self):
        class FakeYdl:
            def __init__(self, options):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def extract_info(self, url, download=False):
                return {
                    "formats": [
                        {"format_id": "137", "vcodec": "avc1", "acodec": "none"}
                    ]
                }

        engine = HypexEngine('/tmp/hypex_engine_test')
        needs_merge, pair = engine._requires_native_merge(
            FakeYdl, "https://example.com/video", "137"
        )
        self.assertTrue(needs_merge)
        self.assertEqual(pair, ["137", "bestaudio[ext=m4a][acodec^=mp4a]/bestaudio[acodec^=mp4a]"])

    def test_non_h264_selected_format_uses_h264_fallback(self):
        class FakeYdl:
            def __init__(self, options):
                pass
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def extract_info(self, url, download=False):
                return {"formats": [
                    {"format_id": "303", "vcodec": "vp9", "acodec": "none", "height": 1080}
                ]}
        engine = HypexEngine('/tmp/hypex_engine_test')
        needs_merge, pair = engine._requires_native_merge(
            FakeYdl, "https://example.com/video", "303"
        )
        self.assertTrue(needs_merge)
        self.assertEqual(pair[0], "bestvideo[height<=1080][vcodec^=avc1]/bestvideo[vcodec^=avc1]")
        self.assertIn("acodec^=mp4a", pair[1])

    def test_native_merge_adds_codec_filters_to_format_pairs(self):
        engine = HypexEngine('/tmp/hypex_engine_test')
        pair = engine._prefer_mux_compatible_codecs([
            "bestvideo[height<=1080]", "bestaudio"
        ])
        self.assertEqual(pair, [
            "bestvideo[height<=1080][vcodec^=avc1]",
            "bestaudio[acodec^=mp4a]"
        ])

    def test_error_classification(self):
        err1 = classify_error(Exception("Connection timed out after 30000ms"))
        self.assertEqual(err1.code, "NETWORK_ERROR")
        err2 = classify_error(Exception("This video is unavailable"))
        self.assertEqual(err2.code, "VIDEO_UNAVAILABLE")
        err3 = classify_error(Exception("Sign in to confirm your age"))
        self.assertEqual(err3.code, "AGE_RESTRICTED")

    def test_cookie_validation(self):
        cm = CookieManager("/tmp/hypex_test")
        self.assertFalse(cm.validate_netscape_format("invalid cookie format"))
        valid = "# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t2147483647\tSID\tvalue123"
        self.assertTrue(cm.validate_netscape_format(valid))

    def test_playlist_parsing(self):
        mock_info = {
            "id": "PL123",
            "title": "Cool Playlist",
            "entries": [
                {"id": "v1", "title": "Video 1", "duration": 120},
                {"id": "v2", "title": "Video 2", "duration": 340}
            ]
        }
        parsed = PlaylistExtractor.parse_playlist(mock_info)
        self.assertEqual(parsed["playlist_id"], "PL123")
        self.assertEqual(parsed["video_count"], 2)
        self.assertEqual(parsed["items"][0]["video_id"], "v1")

    def test_format_catalog_is_bounded(self):
        raw = [
            {"format_id": str(i), "ext": "mp4", "vcodec": "avc1", "acodec": "mp4a",
             "height": i, "tbr": float(i)}
            for i in range(100)
        ]
        self.assertLessEqual(len(FormatManager.parse_formats(raw)), FormatManager.MAX_VISIBLE_FORMATS)


if __name__ == '__main__':
    unittest.main()
