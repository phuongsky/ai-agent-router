import tempfile
import unittest
from pathlib import Path
from uto.core import estimate_tokens, optimize_output, search_context

class CoreTests(unittest.TestCase):
    def test_estimate(self):
        self.assertEqual(estimate_tokens('1234'), 1)
        self.assertEqual(estimate_tokens('12345'), 2)

    def test_optimizer_deduplicates_but_keeps_critical(self):
        source = 'INFO ready\nINFO ready\nERROR database unavailable\nTraceback (most recent call last):\n  File "app.py", line 4\n'
        result, metrics = optimize_output(source, 'unit-test')
        self.assertEqual(result.splitlines().count('INFO ready'), 1)
        self.assertIn('ERROR database unavailable', result)
        self.assertIn('Traceback (most recent call last):', result)
        self.assertIn('  File "app.py", line 4', result)
        self.assertGreater(metrics['removed_lines'], 0)

    def test_search_is_read_only_and_finds_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'sample.cs'
            p.write_text('public class StudentService {\n  public void AssignStudent() {}\n}\n', encoding='utf-8')
            result = search_context(tmp, 'AssignStudent')
            self.assertGreaterEqual(result['matches_found'], 1)
            self.assertTrue(p.exists())

if __name__ == '__main__':
    unittest.main()
