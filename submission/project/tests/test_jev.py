import importlib.util
import io
import json
import sys
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

sys.dont_write_bytecode = True
from src.data import ROOT, load_config
from src.jev import ask_jev, NoRedirect


class JevTests(unittest.TestCase):
    def setUp(self):
        self.config = load_config()["beige_book"]

    def call(self, state):
        return ask_jev(self.config, state, self.config["question"],
                       self.config["criteria"], "dummy-credential")

    def test_payload_preserves_beige_and_accepts_integer_sector_years(self):
        for state, expected in [
            ("text\ufffd", "text-"),
            ({"previous_report": "old\ufffd", "current_report": "new"},
             {"previous_report": "old-", "current_report": "new"}),
            ({"ticker": "A", "sp500_member_from": 1970, "sp500_member_until": 1977},
             {"ticker": "A", "sp500_member_from": 1970, "sp500_member_until": 1977}),
        ]:
            with self.subTest(state=state), patch("src.jev.build_opener") as build:
                build.return_value.open.return_value = io.BytesIO(b'{"ok": true}')
                self.assertEqual(self.call(state), {"ok": True})
                request = build.return_value.open.call_args.args[0]
                self.assertEqual(request.full_url, self.config["api_url"])
                self.assertEqual(json.loads(request.data), {
                    "model": self.config["model"], "state": expected,
                    "questions": {"regime": {"type": "choice",
                        "instructions": self.config["question"], "criteria": self.config["criteria"]}},
                })
                self.assertIsInstance(build.call_args.args[0], NoRedirect)

    def test_retries_only_retryable_http_errors(self):
        with patch("src.jev.build_opener") as build, patch("src.jev.time.sleep") as sleep:
            build.return_value.open.side_effect = [
                HTTPError("https://example.invalid", 429, "private error body", {}, None),
                HTTPError("https://example.invalid", 503, "private error body", {}, None),
                io.BytesIO(b'{}'),
            ]
            self.assertEqual(self.call("text"), {})
            self.assertEqual([c.args[0] for c in sleep.call_args_list], [1, 2])

    def test_errors_are_sanitized_and_redirect_is_not_followed(self):
        for code in [301, 302, 307, 308, 400, 401, 403, 429, 500]:
            with self.subTest(code=code), patch("src.jev.build_opener") as build, patch("src.jev.time.sleep"):
                build.return_value.open.side_effect = HTTPError("https://example.invalid", code, "private", {}, None)
                with self.assertRaises(RuntimeError) as error:
                    self.call("text")
                self.assertNotIn("private", str(error.exception))
                self.assertEqual(build.return_value.open.call_count, 3 if code in [429, 500] else 1)
        self.assertIsNone(NoRedirect().redirect_request(None, None, 302, "", {}, "https://other.invalid"))
        with patch("src.jev.build_opener") as build:
            build.return_value.open.side_effect = URLError("private")
            with self.assertRaisesRegex(RuntimeError, "^Jev connection failed; saved labels are retained$"):
                self.call("text")

    def test_complete_beige_files_make_no_api_call(self):
        spec = importlib.util.spec_from_file_location("build_beige", ROOT / "support_scripts" / "experiment_build_beige_book.py")
        beige = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(beige)
        config = {**self.config, "api_key_env": "JEV_TEST_DUMMY_KEY"}
        paths = [ROOT / config["labels"], ROOT / config["change"]["labels"]]
        before = [p.read_bytes() for p in paths]
        with patch.dict("os.environ", {"JEV_TEST_DUMMY_KEY": "dummy"}), patch.object(
            beige, "ask_jev", side_effect=AssertionError("Unexpected API call")
        ):
            summaries = beige.build_summaries(config)
            beige.build_labels(config, summaries)
            beige.build_labels({**config, **config["change"]}, summaries, compare_previous=True)
        self.assertEqual([p.read_bytes() for p in paths], before)


if __name__ == "__main__":
    unittest.main()
