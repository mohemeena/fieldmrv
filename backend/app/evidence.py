"""Collection templates, not carbon-credit methodology certification."""
import math
import re
from datetime import date, datetime, timezone, timedelta
from flask import abort


def field(key, label, kind='text'):
    return {'key': key, 'label': label, 'kind': kind}


TEMPLATES = {
    'biochar': {'label': 'Biochar production', 'activity_type': 'biochar_production',
                'fields': [field('production_date', 'Production date', 'date'), field('feedstock', 'Feedstock'), field('method', 'Production method'), field('quantity_kg', 'Biochar produced (kg)', 'number')],
                'photos': ['production', 'finished_biochar']},
    'forestry': {'label': 'Forestry / tree planting', 'activity_type': 'tree_planting',
                 'fields': [field('planting_date', 'Planting date', 'date'), field('species', 'Tree species'), field('tree_count', 'Trees planted', 'integer'), field('area_ha', 'Area planted (ha)', 'number')],
                 'photos': ['site', 'planted_trees']},
    'soil_carbon': {'label': 'Soil carbon', 'activity_type': 'soil_management',
                    'fields': [field('activity_date', 'Activity date', 'date'), field('practice', 'Management practice'), field('area_ha', 'Area treated (ha)', 'number'), field('sample_reference', 'Soil sample reference'), field('sample_depth_cm', 'Sample depth (cm)', 'number')],
                    'photos': ['treated_plot', 'soil_sample']},
    'cookstoves': {'label': 'Clean cookstoves', 'activity_type': 'cookstove_installation',
                   'fields': [field('installation_date', 'Installation date', 'date'), field('stove_model', 'Stove model'), field('stove_count', 'Stoves installed', 'integer'), field('household_reference', 'Household reference'), field('serial_reference', 'Serial / inventory reference')],
                   'photos': ['installed_stove', 'serial_label']},
}


def requirements(project):
    template = TEMPLATES.get(project.project_type)
    if not template:
        abort(400, description='Unsupported project type; ask your manager to configure a supported type.')
    config = project.evidence_config or {}
    configured = config.get('fields')
    fields = configured if configured is not None else template['fields']
    fields = [{**f, **config.get('field_rules', {}).get(f['key'], {})} for f in fields]
    required = [f['key'] for f in fields if f.get('required', True)]
    return {**template, 'fields': fields, 'gps_required': False, 'photo_gps_verification': True, 'min_photos': max(len(template['photos']), config.get('min_photos', 0)),
            'required_fields': list(dict.fromkeys(required + config.get('required_fields', [])))}


def validate_config(project_type, config):
    if project_type not in TEMPLATES:
        abort(400, description='Choose biochar, forestry, soil_carbon, or cookstoves.')
    if not isinstance(config, dict) or set(config) - {'min_photos', 'required_fields', 'fields', 'field_rules', 'max_photo_age_days', 'ai_review'}:
        abort(400, description='evidence_config accepts min_photos, required_fields, and fields only.')
    rubric = config.get('ai_review', {})
    checks = {'completeness', 'consistency', 'quantities', 'dates', 'photo_support'}
    if (not isinstance(rubric, dict) or set(rubric) - {'checks', 'guidance'}
        or not isinstance(rubric.get('checks', []), list)
        or len(rubric.get('checks', [])) > len(checks)
        or any(not isinstance(c, str) or c not in checks for c in rubric.get('checks', []))
        or len(set(rubric.get('checks', []))) != len(rubric.get('checks', []))
        or not isinstance(rubric.get('guidance', ''), str) or len(rubric.get('guidance', '')) > 2000):
        abort(400, description='AI review needs supported, unique checks and guidance of at most 2000 characters.')
    if type(config.get('min_photos', 0)) is not int or not 0 <= config.get('min_photos', 0) <= 8:
        abort(400, description='min_photos must be an integer from 0 to 8.')
    custom = config.get('fields')
    if custom is not None:
        if not isinstance(custom, list) or len(custom) > 40:
            abort(400, description='Provide at most 40 fields.')
        seen = set()
        reserved = {'project', 'site', 'batch', 'notes', 'batch_reference', 'submit', 'fields', 'photos', 'message', 'correction_of', 'correction_revision'}
        for f in custom:
            if (not isinstance(f, dict) or set(f) - {'key', 'label', 'kind', 'required'}
                or not isinstance(f.get('key'), str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,63}', f['key'])
                or f['key'] in reserved or f['key'] in seen
                or not isinstance(f.get('label'), str) or not 1 <= len(f['label'].strip()) <= 200
                or f.get('kind') not in ('text', 'date', 'number', 'integer')
                or type(f.get('required', True)) is not bool):
                abort(400, description='Each field needs a unique key, label, supported kind, and boolean required value.')
            seen.add(f['key'])
    rules = config.get('field_rules', {})
    definitions = custom if custom is not None else TEMPLATES[project_type]['fields']
    by_key = {f['key']: f for f in definitions}
    if not isinstance(rules, dict) or set(rules) - set(by_key):
        abort(400, description='Field rules must reference fields in this project.')
    for key, rule in rules.items():
        if not isinstance(rule, dict) or set(rule) - {'min', 'max', 'unit', 'max_length', 'help'}:
            abort(400, description='Field rules support min, max, unit, max_length, and help.')
        for limit in ('min', 'max'):
            if limit in rule and (by_key[key]['kind'] not in ('number','integer') or type(rule[limit]) not in (int,float) or not math.isfinite(rule[limit]) or not 0 <= rule[limit] <= 1e9):
                abort(400, description='Numeric bounds must be finite nonnegative values at most one billion.')
        if rule.get('min',0) > rule.get('max',1e9): abort(400, description='Minimum cannot exceed maximum.')
        if 'max_length' in rule and (by_key[key]['kind']!='text' or type(rule['max_length']) is not int or not 1 <= rule['max_length'] <= 200):
            abort(400, description='Text max_length must be 1 to 200.')
        for label in ('unit','help'):
            if label in rule and (not isinstance(rule[label],str) or len(rule[label]) > 200):
                abort(400, description='Field units and help text must be at most 200 characters.')
    age=config.get('max_photo_age_days',365)
    if type(age) is not int or not 1 <= age <= 3650: abort(400, description='Photo age must be 1 to 3650 days.')
    fields = config.get('required_fields', [])
    if not isinstance(fields, list) or any(not isinstance(f, str) or not f or len(f) > 200 for f in fields):
        abort(400, description='required_fields must be a list of field names.')
    allowed = {f['key'] for f in (custom if custom is not None else TEMPLATES[project_type]['fields'])} | {'notes', 'batch_reference'}
    if any(f not in allowed for f in fields):
        abort(400, description='required_fields must reference supported form fields.')


def validate_activity(project, body):
    rules = requirements(project)
    data = body.get('data')
    if not isinstance(data, dict):
        abort(400, description='data must be an object')
    if set(data) - ({f['key'] for f in rules['fields']} | {'notes', 'batch_reference'}):
        abort(400, description='The project form changed or contains unsupported fields. Refresh the form and check your saved draft.')
    if body.get('activity_type', rules['activity_type']) != rules['activity_type']:
        abort(400, description='activity_type does not match project type')
    for key in rules['required_fields']:
        if key not in data or data[key] is None or isinstance(data[key], str) and not data[key].strip():
            abort(400, description=f'{key} is required')
    for f in rules['fields']:
        value = data.get(f['key'])
        if value is None or value == '':
            continue
        if f['kind'] in ('number', 'integer'):
            if type(value) not in (int, float) or not math.isfinite(value) or value <= 0 or value > 1e9 or f['kind'] == 'integer' and value != int(value):
                abort(400, description=f"{f['key']} must be a positive {'whole number' if f['kind'] == 'integer' else 'finite quantity'} at most 1 billion")
            if not f.get('min',0) <= value <= f.get('max',1e9):
                abort(400, description=f"{f['key']} must be between {f.get('min',0)} and {f.get('max',1e9)} {f.get('unit','')}")
        elif f['kind'] == 'date':
            try:
                if not isinstance(value, str) or len(value) != 10 or date.fromisoformat(value) > datetime.now(timezone.utc).date():
                    raise ValueError()
            except (ValueError, TypeError):
                abort(400, description=f"{f['key']} must be a valid YYYY-MM-DD date, not in the future")
        elif not isinstance(value, str) or len(value) > f.get('max_length',200):
            abort(400, description=f"{f['key']} must be text at most 200 characters")
    for key, limit in [('notes', 4000), ('batch_reference', 200)]:
        if key in data and (not isinstance(data[key], str) or len(data[key]) > limit):
            abort(400, description=f'{key} must be text at most {limit} characters')
    for key, limit in [('captured_lat', 90), ('captured_lng', 180)]:
        value = body.get(key)
        if value is not None and (type(value) not in (int, float) or not math.isfinite(value) or abs(value) > limit):
            abort(400, description=f'{key} must be between {-limit} and {limit} when provided')
    if (body.get('captured_lat') is None) != (body.get('captured_lng') is None):
        abort(400, description='Provide both optional browser GPS coordinates, or neither.')
    try:
        captured = datetime.fromisoformat(body.get('captured_at', '').replace('Z', '+00:00'))
        if captured.tzinfo is None or captured > datetime.now(timezone.utc) + timedelta(minutes=5):
            raise ValueError()
    except (ValueError, TypeError, AttributeError):
        abort(400, description='captured_at requires a valid timestamp with timezone, not in the future')
    photos = body.get('photos', [])
    if not isinstance(photos, list) or not rules['min_photos'] <= len(photos) <= 8:
        abort(400, description=f"Provide {rules['min_photos']} to 8 photos")
    decoded = []
    for photo in photos:
        if not isinstance(photo, dict) or photo.get('category') not in rules['photos']:
            abort(400, description='Each photo must have a required evidence category')
        from .media import decode_photo
        photo, raw = decode_photo(photo)
        decoded.append((photo, raw))
    if set(rules['photos']) - {p['category'] for p in photos}:
        abort(400, description='Provide a photo for every evidence category')
    import hashlib
    if len({hashlib.sha256(raw).hexdigest() for _, raw in decoded}) != len(decoded):
        abort(400, description='Use distinct photos for each piece of evidence')
    return rules, captured, decoded
