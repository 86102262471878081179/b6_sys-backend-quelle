"""Tests fuer die fail-closed Gates externer Aufrufe (siehe SECURITY_EXTERNAL_CALLS.md)."""

import asyncio
import unittest
from unittest.mock import patch

import main


class ExternalGateDefaultsTest(unittest.TestCase):
    def test_external_calls_disabled_by_default(self):
        self.assertFalse(main.EXTERNAL_AI_ENABLED)
        self.assertFalse(main.TELEMETRY_ENABLED)
        self.assertFalse(main.NEO4J_ENABLED)
        self.assertIsNone(main.client)
        self.assertIsNone(main._neo4j.driver)

    def test_cors_allowlist_has_no_wildcard(self):
        self.assertNotIn("*", main.ALLOWED_ORIGINS)
        self.assertTrue(main.ALLOWED_ORIGINS)


class AnonymizerTest(unittest.TestCase):
    def test_disabled_gate_blocks_everything(self):
        with patch.object(main, "EXTERNAL_AI_ENABLED", False):
            self.assertIsNone(main._anonymize_for_external("harmlose Frage"))

    def test_redacts_personal_data_when_enabled(self):
        text = (
            "Mail an max.mustermann@example.de, IBAN DE89 3704 0044 0532 0130 00, "
            "Tel +49 171 2345678, siehe https://example.de/geheim?token=abc"
        )
        with patch.object(main, "EXTERNAL_AI_ENABLED", True):
            out = main._anonymize_for_external(text)
        self.assertIsNotNone(out)
        self.assertNotIn("max.mustermann@example.de", out)
        self.assertNotIn("DE89", out)
        self.assertNotIn("2345678", out)
        self.assertNotIn("example.de/geheim", out)
        self.assertIn("[E-MAIL]", out)
        self.assertIn("[IBAN]", out)

    def test_secrets_block_external_call(self):
        with patch.object(main, "EXTERNAL_AI_ENABLED", True):
            self.assertIsNone(main._anonymize_for_external("api_key=geheim123"))
            self.assertIsNone(main._anonymize_for_external("Bearer abcdefghijklmnop"))
            self.assertIsNone(main._anonymize_for_external(main.EXPECTED_SEAL))
            self.assertIsNone(main._anonymize_for_external(main.MASTER_SEAL))

    def test_clean_text_passes_when_enabled(self):
        with patch.object(main, "EXTERNAL_AI_ENABLED", True):
            self.assertEqual(
                main._anonymize_for_external("Was ist Ring 4?"),
                "Was ist Ring 4?",
            )


class AllowlistTest(unittest.TestCase):
    def test_wildcard_origin_is_ignored(self):
        origins = main._parse_allowed_origins("*")
        self.assertNotIn("*", origins)
        self.assertEqual(origins, main._DEFAULT_ALLOWED_ORIGINS)

    def test_origin_rules(self):
        self.assertEqual(
            main._parse_allowed_origins("https://cockpit.example.de"),
            ["https://cockpit.example.de"],
        )
        self.assertEqual(
            main._parse_allowed_origins("http://evil.example.de"),
            main._DEFAULT_ALLOWED_ORIGINS,
        )
        self.assertEqual(
            main._parse_allowed_origins("http://localhost:3000/"),
            ["http://localhost:3000"],
        )
        self.assertEqual(
            main._parse_allowed_origins("https://example.de/pfad"),
            main._DEFAULT_ALLOWED_ORIGINS,
        )

    def test_registry_url_allowlist(self):
        self.assertTrue(
            main._registry_url_allowed(
                "https://raw.githubusercontent.com/86102262471878081179/"
                "b6_sys-backend-quelle/main/aragon_registry_200.csv.md"
            )
        )
        self.assertFalse(main._registry_url_allowed("http://raw.githubusercontent.com/x"))
        self.assertFalse(main._registry_url_allowed("https://evil.example.de/x"))
        self.assertFalse(
            main._registry_url_allowed("https://user:pass@raw.githubusercontent.com/x")
        )


class HealthTest(unittest.TestCase):
    def test_health_reports_gates_without_hash(self):
        payload = asyncio.run(main.health())
        self.assertEqual(payload["status"], "HEALTHY")
        self.assertNotIn("worm_last_hash", payload)
        features = payload["features"]
        self.assertFalse(features["external_ai_enabled"])
        self.assertFalse(features["telemetry_enabled"])
        self.assertFalse(features["deepseek_external"])
        self.assertTrue(features["cors_restricted"])


if __name__ == "__main__":
    unittest.main()
