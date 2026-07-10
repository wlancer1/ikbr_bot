import tempfile
import unittest
from pathlib import Path

from ibkr_bot.env_config import (
    env_float,
    env_int,
    env_path,
    env_str,
    load_env_file,
)


class EnvConfigTests(unittest.TestCase):
    def test_loads_key_values_from_dotenv_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text(
                "\n".join(
                    [
                        "IBKR_BOT_HOST=0.0.0.0",
                        "IBKR_BOT_PORT=9000",
                        "QUOTED_VALUE=\"hello world\"",
                        "# comment",
                    ]
                ),
                encoding="utf-8",
            )

            values = load_env_file(path)

            self.assertEqual(values["IBKR_BOT_HOST"], "0.0.0.0")
            self.assertEqual(values["IBKR_BOT_PORT"], "9000")
            self.assertEqual(values["QUOTED_VALUE"], "hello world")

    def test_reads_typed_values_with_fallbacks(self):
        values = {
            "PORT": "8001",
            "EQUITY": "250000.5",
            "DATA_DIR": "data/custom",
        }

        self.assertEqual(env_str(values, "MISSING", "fallback"), "fallback")
        self.assertEqual(env_int(values, "PORT", 8000), 8001)
        self.assertEqual(env_float(values, "EQUITY", 100000), 250000.5)
        self.assertEqual(env_path(values, "DATA_DIR", Path("data/market")), Path("data/custom"))


if __name__ == "__main__":
    unittest.main()
