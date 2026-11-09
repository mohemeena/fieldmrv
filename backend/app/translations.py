"""Generate public UI catalogs through one selected translation provider.

Only source-controlled interface text is sent, never user records or photos.
Generation is explicit, so visitors cannot trigger provider costs.
"""
import csv
import hashlib
from html import escape
from html.parser import HTMLParser
from datetime import datetime, timezone
import json
import os
import re
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse
import click
from flask import current_app

CODES = ('en', 'es', 'fr', 'hi', 'ur', 'bn', 'ta', 'te', 'ne')


def provider_request(base, path, payload=None, headers=None):
    parsed = urlparse(base)
    if parsed.scheme != 'https' and not (parsed.scheme == 'http' and parsed.hostname in ('localhost', '127.0.0.1', '::1')):
        raise ValueError('Translation URL must use HTTPS, or HTTP on localhost.')
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError('Use a translation base URL without credentials, query or fragment.')
    req = Request(base.rstrip('/') + path, data=json.dumps(payload).encode() if payload is not None else None,
                  headers={'Content-Type': 'application/json', **(headers or {})})
    with urlopen(req, timeout=30) as response:
        raw = response.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise ValueError('Translation response too large.')
        return json.loads(raw)


def validate_translations(texts, result):
    if not isinstance(result, list) or len(result) != len(texts):
        raise ValueError('Translation provider returned the wrong number of translations.')
    for source, value in zip(texts, result):
        if not isinstance(value, str) or not value.strip() or len(value) > 12000:
            raise ValueError('Translation provider returned invalid text.')
        if sorted(re.findall(r'\{\w+\}', source)) != sorted(re.findall(r'\{\w+\}', value)):
            raise ValueError('Translation changed a required placeholder; existing catalog preserved.')
    return result


def translate_batch(base, key, target, texts):
    """LibreTranslate adapter retained for explicitly configured self-hosting."""
    payload = {'q': texts, 'source': 'en', 'target': target, 'format': 'text'}
    if key:
        payload['api_key'] = key
    result = provider_request(base, '/translate', payload).get('translatedText')
    return validate_translations(texts, result)


def google_batch(key, target, texts):
    # Protect dynamic slots from being translated (e.g. value1 -> valor1).
    protected = any(re.search(r'\{\w+\}', text) for text in texts)
    queries = [re.sub(r'\{\w+\}', lambda match: '<span translate="no" class="notranslate">' + match.group() + '</span>',
                      escape(text)) for text in texts] if protected else texts
    response = provider_request('https://translation.googleapis.com', '/language/translate/v2',
        {'q': queries, 'source': 'en', 'target': target, 'format': 'html' if protected else 'text', 'model': 'nmt'},
        headers={'X-Goog-Api-Key': key})
    rows = response.get('data', {}).get('translations')
    result = [row.get('translatedText') for row in rows] if isinstance(rows, list) else None
    if protected and isinstance(result, list):
        class PlainText(HTMLParser):
            def __init__(self): super().__init__(convert_charrefs=True); self.parts = []
            def handle_data(self, data): self.parts.append(data)
        decoded = []
        for value in result:
            if not isinstance(value, str): raise ValueError('Translation provider returned invalid text.')
            parser = PlainText(); parser.feed(value); parser.close(); decoded.append(''.join(parser.parts))
        result = decoded
    return validate_translations(texts, result)


def supported_targets(provider, base, key):
    if provider == 'google':
        response = provider_request('https://translation.googleapis.com', '/language/translate/v2/languages',
                                    headers={'X-Goog-Api-Key': key})
        return {item.get('language') for item in response.get('data', {}).get('languages', [])}
    languages = provider_request(base, '/languages')
    english = next((item for item in languages if item.get('code') == 'en'), {})
    return set(english.get('targets', []))


def register(app):
    @app.cli.command('translate-ui')
    @click.option('--language', type=click.Choice(CODES[1:]))
    @click.option('--all', 'all_languages', is_flag=True, help='Generate all eight non-English languages together.')
    @click.option('--refresh', is_flag=True, help='Regenerate existing translations using the same provider.')
    @click.option('--dry-run', is_flag=True, help='Show text volume without credentials or provider calls.')
    def translate_ui(language, all_languages, refresh, dry_run):
        """Generate UI translations; publish only when every requested language succeeds."""
        if bool(language) == bool(all_languages):
            raise click.UsageError('Choose either --language CODE or --all.')
        path = Path(current_app.static_folder) / 'translations/catalog.json'
        catalog = json.loads(path.read_text())
        targets = CODES[1:] if all_languages else (language,)
        provider = os.getenv('TRANSLATION_PROVIDER', 'google').strip().lower()
        if provider not in ('google', 'libretranslate'):
            raise click.ClickException('TRANSLATION_PROVIDER must be google or libretranslate.')
        planned = {code: [source for source, values in catalog.items() if refresh or not values.get(code)] for code in targets}
        characters = sum(len(source) for sources in planned.values() for source in sources)
        click.echo(f'Provider: {provider}; languages: {", ".join(targets)}; source characters across languages: {characters}.')
        if dry_run:
            for code, sources in planned.items():
                click.echo(f'{code}: {len(sources)} entries')
            click.echo('Dry run only. No API calls or catalog changes.')
            return
        key = os.getenv('TRANSLATION_API_KEY', '').strip()
        base = os.getenv('TRANSLATION_API_URL', '').strip()
        if provider == 'google' and not key:
            raise click.ClickException('Set TRANSLATION_API_KEY in backend/.env for Google Cloud Translation (Basic v2).')
        if provider == 'libretranslate' and not base:
            raise click.ClickException('Set TRANSLATION_API_URL and optionally TRANSLATION_API_KEY in backend/.env.')
        try:
            supported = supported_targets(provider, base, key)
            unsupported = set(targets) - supported
            if unsupported:
                raise click.ClickException('Provider does not support requested languages: ' + ', '.join(sorted(unsupported)))
            for code, sources in planned.items():
                for start in range(0, len(sources), 20):
                    batch = sources[start:start+20]
                    values = google_batch(key, code, batch) if provider == 'google' else translate_batch(base, key, code, batch)
                    for source, value in zip(batch, values):
                        catalog[source][code] = value
                click.echo(f'{code}: generated {len(sources)} entries (not yet published).')
        except click.ClickException:
            raise
        except Exception as exc:
            # Provider responses may contain credentials. Never print their body or URL.
            raise click.ClickException('Translation failed; catalog unchanged (' + type(exc).__name__ + '). Check provider support/configuration.') from None
        metadata_path = path.with_name('generation.json')
        metadata = json.loads(metadata_path.read_text()) if metadata_path.exists() else {'languages': {}}
        temporary = path.with_suffix('.tmp')
        contents = json.dumps(catalog, ensure_ascii=False, indent=2) + '\n'
        temporary.write_text(contents)
        temporary.replace(path)
        # This manifest attests provider generation and completeness, not human approval.
        metadata['catalog_sha256'] = hashlib.sha256(contents.encode()).hexdigest()
        for code, sources in planned.items():
            if refresh:
                metadata['languages'][code] = {'provider': provider, 'generated_at': datetime.now(timezone.utc).isoformat(),
                    'source_count': len(sources), 'native_review': 'pending'}
            elif sources:
                metadata['languages'][code] = {'provider': 'mixed-or-partial', 'last_provider': provider,
                    'generated_at': datetime.now(timezone.utc).isoformat(), 'native_review': 'pending'}
        metadata_path.write_text(json.dumps(metadata, indent=2) + '\n')
        click.echo('Catalog published. Native-speaker review is still required. Run translation-publish to update offline caches.')

    @app.cli.command('translation-status')
    def status():
        """Report real completeness without treating legacy translations as provider-generated."""
        path = Path(current_app.static_folder) / 'translations/catalog.json'
        catalog = json.loads(path.read_text())
        metadata_path = path.with_name('generation.json')
        metadata = json.loads(metadata_path.read_text()) if metadata_path.exists() else {}
        matches = metadata.get('catalog_sha256') == hashlib.sha256(path.read_bytes()).hexdigest()
        for code in CODES[1:]:
            missing = sum(not values.get(code) for values in catalog.values())
            record = metadata.get('languages', {}).get(code, {}) if matches else {}
            click.echo(f'{code}: {len(catalog)-missing}/{len(catalog)} translated; provider: {record.get("provider", "legacy/unverified")}; native review: pending')

    @app.cli.command('translation-publish')
    def publish():
        """Refresh shell cache fingerprints after a catalog update; no draft data is removed."""
        static = Path(current_app.static_folder)
        # Include every cached shell asset, so UI fixes also reach offline clients.
        worker_source=(static/'sw.js').read_text()
        assets={'translations/catalog.json', *re.findall(r"'/static/([^']+)'", worker_source)}
        fingerprint=hashlib.sha256()
        for name in sorted(assets):
            path=static/name
            if not path.is_file():raise click.ClickException('Missing offline asset: '+name)
            content=path.read_bytes()
            if name=='offline-status.js':content=re.sub(rb'fieldmrv-shell-[a-zA-Z0-9-]+',b'fieldmrv-shell-VERSION',content)
            fingerprint.update(name.encode()+b'\0'+content)
        digest=fingerprint.hexdigest()[:12]
        updates = []
        for name in ('sw.js', 'offline-status.js'):
            path = static/name
            source = path.read_text()
            source, count = re.subn(r'fieldmrv-shell-[a-zA-Z0-9-]+', 'fieldmrv-shell-i18n-' + digest, source)
            if count != 1:
                raise click.ClickException('Unexpected cache declaration in ' + name)
            updates.append((path, source))
        for path, source in updates:
            path.write_text(source)
        click.echo('Offline shell cache updated. Reload online to install the new catalog; saved drafts are preserved.')

    @app.cli.command('translation-review')
    @click.option('--output', type=click.Path(path_type=Path), required=True)
    def review_export(output):
        """Export translations for native-speaker review without claiming approval."""
        catalog = json.loads((Path(current_app.static_folder) / 'translations/catalog.json').read_text())
        with output.open('x', newline='') as handle:
            writer = csv.writer(handle)
            writer.writerow(['language', 'source', 'translation', 'suggested_correction', 'reviewer', 'status', 'notes'])
            for source, values in catalog.items():
                for code in CODES[1:]:
                    writer.writerow([code, source, values.get(code, ''), '', '', 'pending', ''])
        click.echo('Review worksheet created. All entries remain pending.')
