"""Inventory built-in text for the single-provider catalog; never read user data.

Covers HTML labels/attributes, JS literals and simple templates, and Python error
messages. Complex nested JS expressions still need manual entries and UI review.
"""
import ast
import json
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def collect(root=ROOT):
    path = root / 'app/static/translations/catalog.json'
    catalog = json.loads(path.read_text())

    def add(text, human_only=False):
        text = ' '.join(text.split())
        if (not text or not re.search('[A-Za-z]', text) or any(mark in text for mark in ('{{', '{%', '}}', '%}'))
                or text in ('Field', 'MRV', 'FieldMRV')):
            return
        if human_only and (len(re.findall('[A-Za-z]', text)) < 4 or not re.search(r'[A-Za-z]\s+[A-Za-z]', text)
                           or text.startswith(('#', '.', '/', 'http')) or re.search(r'#[A-Za-z]', text)
                           or any(mark in text for mark in ('=>', '</', 'document.', 'querySelector', '[', ']', '\\'))):
            return
        catalog.setdefault(text, {'en': text})

    class Text(HTMLParser):
        def __init__(self): super().__init__(); self.skip = 0
        def handle_starttag(self, tag, attrs):
            if tag in ('script', 'style'): self.skip += 1
            for key, value in attrs:
                if key in ('placeholder', 'aria-label', 'title', 'data-label') and value: add(value)
        def handle_endtag(self, tag):
            if tag in ('script', 'style'): self.skip = max(0, self.skip - 1)
        def handle_data(self, text):
            if not self.skip: add(text)

    for page in [*sorted((root/'app/templates').glob('*.html')), root/'app/static/offline.html']:
        Text().feed(page.read_text())
    for script in (root/'app/static').glob('*.js'):
        if script.name in ('translation-core.js', 'sw.js'): continue
        source = script.read_text()
        # Mask template literals first so quoted JS expressions are not mistaken for text.
        templates = re.findall(r'`([^`\n]*)`', source)
        source = re.sub(r'`[^`\n]*`', '', source)
        for match in re.finditer(r"'((?:\\.|[^'\\\n])*)'|\"((?:\\.|[^\"\\\n])*)\"", source):
            value = match.group(1) if match.group(1) is not None else match.group(2)
            add(re.sub(r"\\(['\"\\])", r'\1', value), human_only=True)
        for value in templates:
            # Nested template expressions must be split into explicit UI labels manually.
            if value.count('${') != len(re.findall(r'\$\{[^{}]*\}', value)): continue
            counter = [0]
            def placeholder(match):
                counter[0] += 1
                return '{value' + str(counter[0]) + '}'
            value = re.sub(r'\$\{[^{}]*\}', placeholder, value)
            if len(re.findall('[A-Za-z]', re.sub(r'\{\w+\}', '', value))) >= 10:
                add(value, human_only=True)
    for module in (root/'app').glob('*.py'):
        tree = ast.parse(module.read_text())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call): continue
            name = node.func.id if isinstance(node.func, ast.Name) else ''
            values = [kw.value for kw in node.keywords if kw.arg == 'description']
            if name in ('ValueError', 'RuntimeError'):
                values.extend(node.args[:1])
            for value in values:
                if isinstance(value, ast.Constant) and isinstance(value.value, str): add(value.value)
                elif isinstance(value, ast.JoinedStr):
                    parts = []; count = 0
                    for item in value.values:
                        if isinstance(item, ast.Constant): parts.append(str(item.value))
                        else: count += 1; parts.append('{value' + str(count) + '}')
                    add(''.join(parts))
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + '\n')
    return len(catalog)


if __name__ == '__main__':
    print(f'Catalog contains {collect()} UI entries; run translate-ui --all --refresh to use one provider throughout.')
