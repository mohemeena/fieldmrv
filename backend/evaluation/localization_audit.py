"""Inventory static UI fallback text; this measures coverage, never language quality."""
import json,re
from html.parser import HTMLParser
from pathlib import Path

root=Path(__file__).resolve().parents[1]
source=(root/'app/static/languages.js').read_text()
entries=[]
for block in re.findall(r'const (?:extraRows|rows)=`(.*?)`;',source,re.S):
    entries.extend(line.split('|') for line in block.splitlines() if line.strip())
errors=[row[0] for row in entries if len(row)!=9]
if errors:raise SystemExit('Incomplete dictionary rows: '+repr(errors))
keys={row[0] for row in entries}
class Text(HTMLParser):
    def __init__(self):super().__init__();self.skip=0;self.text=[]
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'):self.skip+=1
    def handle_endtag(self,tag):
        if tag in ('script','style'):self.skip=max(0,self.skip-1)
    def handle_data(self,data):
        value=' '.join(data.split())
        if not self.skip and value and '{{' not in value and '{%' not in value and re.search('[A-Za-z]',value) and value not in ('Field','MRV','FieldMRV'):
            self.text.append(value)
missing={}
for path in [*sorted((root/'app/templates').glob('*.html')),root/'app/static/offline.html']:
    parser=Text();parser.feed(path.read_text())
    for value in parser.text:
        if value not in keys:missing.setdefault(value,[]).append(str(path.relative_to(root)))
result={'scope':'Static HTML text candidates only. Dynamic JS/API text and translation quality need separate review.',
        'language_count':9,'dictionary_entries':len(keys),'untranslated_static_candidates':len(missing),'fallback_text':missing}
output=root.parent/'evaluation/results/2026-11-02-localization.json';output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='fallback_text'}))
