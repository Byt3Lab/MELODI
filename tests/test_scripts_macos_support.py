import sys
import unittest
from unittest.mock import patch

from scripts import start


class TestScriptsMacOSSupport(unittest.TestCase):
    def test_start_server_auto_darwin(self):
        with patch.object(sys, "platform", "darwin"), patch(
            "scripts.start.subprocess.run"
        ) as mock_run:
            start.start_server("0.0.0.0", 3000, "prod", "auto", "melodi")
            mock_run.assert_called_once()
            cmd = mock_run.call_args[0][0]
            self.assertIn("hypercorn", cmd)
            self.assertEqual(mock_run.call_args[1]["env"]["MELODI_PLATFORM"], "mac")


if __name__ == "__main__":
    unittest.main()
