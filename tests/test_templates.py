"""A backslash before a quote inside an HTML attribute is not an escape: the browser hands it to JavaScript, which fails with
"Uncaught SyntaxError: Invalid or unexpected token" the moment the page is parsed."""
import glob
import os
import re
import unittest

TEMPLATES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app', 'templates', '*.html')
HANDLER = re.compile(r"""\son\w+\s*=\s*"([^"]*)"|\son\w+\s*=\s*'([^']*)'""")


class TemplateTests(unittest.TestCase):
    def test_no_backslash_quotes_in_inline_event_handlers(self):
        bad = []
        for path in glob.glob(TEMPLATES):
            with open(path, encoding='utf-8') as f:
                for n, line in enumerate(f, 1):
                    for m in HANDLER.finditer(line):
                        if "\\'" in (m.group(1) or m.group(2) or '') or '\\"' in (m.group(1) or m.group(2) or ''):
                            bad.append(f'{os.path.basename(path)}:{n}')
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
