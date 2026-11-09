import json
import pytest
from test_api import client
from app.translations import translate_batch


def test_provider_batch_preserves_placeholders(monkeypatch):
    monkeypatch.setattr('app.translations.provider_request', lambda *a: {'translatedText': ['{n} fotos']})
    assert translate_batch('https://translation.example', 'secret', 'es', ['{n} photos']) == ['{n} fotos']
    monkeypatch.setattr('app.translations.provider_request', lambda *a: {'translatedText': ['fotos']})
    with pytest.raises(ValueError, match='placeholder'):
        translate_batch('https://translation.example', '', 'es', ['{n} photos'])


def test_catalog_is_public_and_has_no_private_text(client):
    response = client.get('/static/translations/catalog.json')
    assert response.status_code == 200
    assert response.json['Project']['es'] == 'Proyecto'
    assert 'test-password' not in response.text


def test_generation_atomic_failure_and_success(client, monkeypatch, tmp_path):
    app = client.application
    monkeypatch.setattr(app, 'static_folder', str(tmp_path))
    folder = tmp_path / 'translations'; folder.mkdir()
    path = folder / 'catalog.json'
    source = {'{n} photos': {'en': '{n} photos'}, 'Project': {'en': 'Project', 'es': 'Proyecto'}}
    path.write_text(json.dumps(source))
    monkeypatch.setenv('TRANSLATION_PROVIDER', 'libretranslate')
    monkeypatch.setenv('TRANSLATION_API_URL', 'https://translation.example')
    def provider(base, route, payload=None):
        if route == '/languages': return [{'code': 'en', 'targets': ['es']}]
        return {'translatedText': ['bad placeholder']}
    monkeypatch.setattr('app.translations.provider_request', provider)
    result = app.test_cli_runner().invoke(args=['translate-ui', '--language', 'es'])
    assert result.exit_code != 0
    assert json.loads(path.read_text()) == source
    monkeypatch.setattr('app.translations.translate_batch', lambda *a: ['{n} fotos'])
    result = app.test_cli_runner().invoke(args=['translate-ui', '--language', 'es'])
    assert result.exit_code == 0, result.output
    assert json.loads(path.read_text())['{n} photos']['es'] == '{n} fotos'
    assert json.loads(path.read_text())['Project']['es'] == 'Proyecto'
    assert 'Native-speaker' in result.output


def test_unsupported_pair_and_missing_config(client, monkeypatch):
    monkeypatch.delenv('TRANSLATION_API_URL', raising=False)
    runner = client.application.test_cli_runner()
    assert runner.invoke(args=['translate-ui', '--language', 'ur']).exit_code != 0
    monkeypatch.setenv('TRANSLATION_PROVIDER', 'libretranslate')
    monkeypatch.setenv('TRANSLATION_API_URL', 'https://translation.example')
    monkeypatch.setattr('app.translations.provider_request', lambda *a: [{'code': 'en', 'targets': ['es']}])
    assert runner.invoke(args=['translate-ui', '--language', 'ur']).exit_code != 0


def test_export_is_pending_and_does_not_overwrite(client, tmp_path):
    output = tmp_path / 'review.csv'
    runner = client.application.test_cli_runner()
    result = runner.invoke(args=['translation-review', '--output', str(output)])
    assert result.exit_code == 0
    assert ',pending,' in output.read_text()
    assert runner.invoke(args=['translation-review', '--output', str(output)]).exit_code != 0


def test_google_adapter_uses_header_and_plain_text(monkeypatch):
    from app.translations import google_batch
    calls = []
    def provider(base, route, payload=None, headers=None):
        calls.append((base, route, payload, headers))
        return {'data': {'translations': [{'translatedText': '{n} fotos'}]}}
    monkeypatch.setattr('app.translations.provider_request', provider)
    assert google_batch('private-key', 'es', ['{n} photos']) == ['{n} fotos']
    base, route, payload, headers = calls[0]
    assert 'private-key' not in base + route
    assert headers == {'X-Goog-Api-Key': 'private-key'}
    assert payload['format'] == 'html' and payload['source'] == 'en'
    assert '<span translate="no"' in payload['q'][0]


def test_all_refresh_replaces_legacy_together_and_records_provider(client, monkeypatch, tmp_path):
    app = client.application
    monkeypatch.setattr(app, 'static_folder', str(tmp_path))
    folder = tmp_path / 'translations'; folder.mkdir()
    path = folder / 'catalog.json'
    source = {'Project': {'en': 'Project', 'es': 'legacy'}}
    path.write_text(json.dumps(source))
    monkeypatch.setenv('TRANSLATION_PROVIDER', 'google')
    monkeypatch.setenv('TRANSLATION_API_KEY', 'private-key')
    codes = ['es', 'fr', 'hi', 'ur', 'bn', 'ta', 'te', 'ne']
    monkeypatch.setattr('app.translations.supported_targets', lambda *a: set(codes))
    monkeypatch.setattr('app.translations.google_batch', lambda key, code, texts: [code + ' generated' for text in texts])
    runner = app.test_cli_runner()
    result = runner.invoke(args=['translate-ui', '--all', '--refresh'])
    assert result.exit_code == 0, result.output
    assert json.loads(path.read_text())['Project'] == {'en': 'Project', **{code: code + ' generated' for code in codes}}
    metadata = json.loads((folder/'generation.json').read_text())
    assert all(row['provider'] == 'google' and row['native_review'] == 'pending' for row in metadata['languages'].values())
    assert 'private-key' not in (folder/'generation.json').read_text()
    assert 'legacy/unverified' not in runner.invoke(args=['translation-status']).output


def test_all_generation_failure_preserves_every_language(client, monkeypatch, tmp_path):
    app = client.application
    monkeypatch.setattr(app, 'static_folder', str(tmp_path))
    folder = tmp_path / 'translations'; folder.mkdir()
    path = folder / 'catalog.json'; source = {'Project': {'en': 'Project', 'es': 'legacy'}}
    path.write_text(json.dumps(source))
    monkeypatch.setenv('TRANSLATION_PROVIDER', 'google'); monkeypatch.setenv('TRANSLATION_API_KEY', 'private-key')
    monkeypatch.setattr('app.translations.supported_targets', lambda *a: {'es','fr','hi','ur','bn','ta','te','ne'})
    def batch(key, code, texts):
        if code == 'ta': raise RuntimeError('private-key provider failure')
        return ['generated']
    monkeypatch.setattr('app.translations.google_batch', batch)
    result = app.test_cli_runner().invoke(args=['translate-ui', '--all', '--refresh'])
    assert result.exit_code != 0 and 'private-key' not in result.output
    assert json.loads(path.read_text()) == source
    assert not (folder/'generation.json').exists()


def test_dry_run_needs_no_key_and_never_calls_provider(client, monkeypatch):
    monkeypatch.delenv('TRANSLATION_API_KEY', raising=False)
    monkeypatch.setenv('TRANSLATION_PROVIDER', 'google')
    def forbidden(*a): raise AssertionError('Provider should not be contacted')
    monkeypatch.setattr('app.translations.provider_request', forbidden)
    runner = client.application.test_cli_runner()
    result = runner.invoke(args=['translate-ui', '--all', '--refresh', '--dry-run'])
    assert result.exit_code == 0 and 'No API calls' in result.output
    assert runner.invoke(args=['translate-ui', '--all', '--language', 'es']).exit_code != 0
    assert runner.invoke(args=['translate-ui', '--all']).exit_code != 0


def test_publish_updates_both_caches_and_leaves_drafts_alone(client, monkeypatch, tmp_path):
    app = client.application; monkeypatch.setattr(app, 'static_folder', str(tmp_path))
    (tmp_path/'translations').mkdir(); (tmp_path/'translations/catalog.json').write_text('{}')
    for name in ('sw.js', 'offline-status.js'): (tmp_path/name).write_text("const cache='fieldmrv-shell-v13';")
    assert app.test_cli_runner().invoke(args=['translation-publish']).exit_code == 0
    assert (tmp_path/'sw.js').read_text() == (tmp_path/'offline-status.js').read_text()
    assert 'fieldmrv-shell-i18n-' in (tmp_path/'sw.js').read_text()


def test_google_preserves_protected_slots_and_decodes_markup_as_text(monkeypatch):
    from app.translations import google_batch
    def provider(base, route, payload=None, headers=None):
        assert payload['format'] == 'html'
        assert '&lt; 10' in payload['q'][0]
        return {'data': {'translations': [{'translatedText': 'Fotos <span class="notranslate">{n}</span> &lt; 10 &amp; más'}]}}
    monkeypatch.setattr('app.translations.provider_request', provider)
    assert google_batch('private-key','es',['Photos {n} < 10 & more']) == ['Fotos {n} < 10 & más']


def test_publish_fingerprints_ui_changes_and_is_stable_when_unchanged(client,monkeypatch,tmp_path):
    app=client.application;monkeypatch.setattr(app,'static_folder',str(tmp_path))
    (tmp_path/'translations').mkdir();(tmp_path/'translations/catalog.json').write_text('{}')
    (tmp_path/'sw.js').write_text("const CACHE = 'fieldmrv-shell-v13';const ASSETS=['/static/field.js','/static/offline-status.js'];")
    (tmp_path/'offline-status.js').write_text("const cache='fieldmrv-shell-v13';")
    (tmp_path/'field.js').write_text('first UI')
    runner=app.test_cli_runner()
    assert runner.invoke(args=['translation-publish']).exit_code==0
    first=(tmp_path/'sw.js').read_text()
    assert runner.invoke(args=['translation-publish']).exit_code==0
    assert (tmp_path/'sw.js').read_text()==first
    (tmp_path/'field.js').write_text('updated UI')
    assert runner.invoke(args=['translation-publish']).exit_code==0
    assert (tmp_path/'sw.js').read_text()!=first
