import os
import unittest
from unittest.mock import patch

from src import visible_cdn


class VisibleCdnUrlTests(unittest.TestCase):
    def setUp(self):
        # Other tests may mark the shared module as failed; each URL test needs a fresh backoff state.
        visible_cdn._failed_at = 0.0

    def test_uses_supabase_edge_functions_when_configured(self):
        with patch.dict(
            os.environ,
            {"SUPABASE_FUNCTIONS_URL": "https://project.supabase.co/functions/v1/"},
            clear=True,
        ):
            self.assertTrue(visible_cdn.available())
            self.assertEqual(
                visible_cdn.url_for("visible-page", visible_cdn.PATH),
                "https://project.supabase.co/functions/v1/visible-page",
            )
            self.assertEqual(
                visible_cdn.url_for("market-snapshot-page", visible_cdn.SNAPSHOT_PATH),
                "https://project.supabase.co/functions/v1/market-snapshot-page",
            )

    def test_preserves_existing_vercel_cdn_fallback(self):
        with patch.dict(os.environ, {"DATA_CDN_URL": "https://api.example.com/"}, clear=True):
            self.assertTrue(visible_cdn.available())
            self.assertEqual(
                visible_cdn.url_for("visible-page", visible_cdn.PATH),
                "https://api.example.com/api/internal/visible-page",
            )
            self.assertEqual(
                visible_cdn.url_for("market-snapshot-page", visible_cdn.SNAPSHOT_PATH),
                "https://api.example.com/api/internal/market-snapshot-page",
            )

    def test_reports_unavailable_without_either_cdn_origin(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(visible_cdn.available())


if __name__ == "__main__":
    unittest.main()
