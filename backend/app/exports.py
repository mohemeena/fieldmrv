"""Authenticated, permission-scoped exports with stable evidence references."""
import csv
import io
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from xml.sax.saxutils import escape
from flask import Blueprint, Response, abort, request, current_app
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle, PageBreak, KeepTogether
import reportlab
from .auth import current_user
from .extensions import db
from .models import Activity, Project
from .routes import membership, parse_uuid, activity_json

bp = Blueprint('exports', __name__)


def safe_cell(value):
    text = str(value if value is not None else '')
    # Quoting alone does not stop spreadsheet formulas, including after whitespace.
    return "'" + text if text.lstrip().startswith(('=', '+', '-', '@')) or text.startswith(('\t', '\r', '\n')) else text


def evidence_url(photo):
    base = current_app.config.get('PUBLIC_BASE_URL') or os.getenv('PUBLIC_BASE_URL') or request.host_url
    if urlsplit(base).scheme not in ('http', 'https'):
        return photo['url']
    return base.rstrip('/') + photo['url']


def csv_bytes(rows):
    out = io.StringIO(newline=''); writer = csv.writer(out)
    writer.writerow(['report_id', 'project_id', 'site', 'submitted_by', 'status', 'received_at', 'correction_of', 'corrected_by',
                     'data_json', 'flags_json', 'review_history_json', 'evidence_json'])
    for a in rows:
        evidence = [{k: p.get(k) for k in ('id', 'category', 'sha256', 'content_type', 'taken_at', 'location_verification')} | {'url': evidence_url(p)} for p in a['photos']]
        values = [a['id'], a['project_id'], a['site_name'], a['submitted_by_name'], a['status'], a['received_at'], a['correction_of'], a['corrected_by'],
                  json.dumps(a['data'], ensure_ascii=False), json.dumps(a['flags'], ensure_ascii=False),
                  json.dumps(a['history'], ensure_ascii=False), json.dumps(evidence, ensure_ascii=False)]
        writer.writerow([safe_cell(v) for v in values])
    return ('\ufeff' + out.getvalue()).encode('utf-8')


def pdf_bytes(project_name, rows):
    font = 'FieldVera'
    if font not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(font, str(Path(reportlab.__file__).parent/'fonts'/'Vera.ttf')))
    styles = getSampleStyleSheet()
    for name in ('Normal', 'BodyText', 'Title', 'Heading1', 'Heading2', 'Heading3'):
        styles[name].fontName = font
    styles['BodyText'].fontSize = 9; styles['BodyText'].leading = 13
    styles.add(ParagraphStyle('SmallField', fontName=font, fontSize=7.5, leading=11, spaceAfter=5, splitLongWords=True))
    def p(value, style='BodyText'):
        return Paragraph(escape(str(value if value is not None else '')).replace('\n','<br/>'), styles[style])
    out=io.BytesIO()
    doc=SimpleDocTemplate(out, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=19*mm, bottomMargin=19*mm,
                          title='FieldMRV evidence report', author='FieldMRV')
    story=[p('FieldMRV evidence report','Title'), p(project_name, 'Heading1'), p(f'{len(rows)} reports in this export. Evidence links require platform access.'),
           p('Photo GPS results compare metadata with the site location saved at submission. They do not establish that metadata is authentic.'), Spacer(1,8*mm)]
    if not rows: story.append(p('No reports match these filters.'))
    for index,a in enumerate(rows):
        if index: story.append(PageBreak())
        story.extend([p(f'Report {index+1} - {a["status"]}', 'Heading1'), p(a['id'], 'SmallField')])
        overview=[('Site',a['site_name']),('Submitted by',a['submitted_by_name']),('Received',a['received_at']),('Captured',a['captured_at']),
                  ('Review delegate',a['reviewer_name']),('Review note',a['review_note']),('Correction of',a['correction_of']),('Replaced by correction',a['corrected_by'])]
        overview += [(key.replace('_',' '), value) for key,value in a['data'].items()]
        table=LongTable([[p(k), p(v)] for k,v in overview], colWidths=[44*mm,130*mm], hAlign='LEFT', splitInRow=1)
        table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('BACKGROUND',(0,0),(0,-1),colors.HexColor('#edf2ec')),
                                   ('LINEBELOW',(0,0),(-1,-1),0.3,colors.HexColor('#d8e0d5')),('LEFTPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7)]))
        story.extend([table, Spacer(1,5*mm), p('Flags and resolutions','Heading2')])
        if not a['flags']: story.append(p('No flags recorded.'))
        for f in a['flags']:
            story.extend([p(f'{f["severity"]} / {f["status"]} / {f["source"]}: {f["message"]}'),
                          p(f'Flag ID: {f["id"]}; resolved by: {f["resolved_by"] or "-"}; resolved at: {f["resolved_at"] or "-"}', 'SmallField'),
                          p(f'Resolution: {f["resolution_note"] or "-"}')])
        story.extend([Spacer(1,4*mm),p('Evidence references','Heading2')])
        for photo in a['photos']:
            v=photo['location_verification']; url=evidence_url(photo)
            story.append(KeepTogether([p(photo['category'].replace('_',' '),'Heading3'),p('Photo ID: '+photo['id'],'SmallField'),
                          p('SHA-256: '+(photo['sha256'] or 'Not available for this legacy evidence'),'SmallField'),
                          p(f'GPS: {v["status"]}; photo coordinates: {v.get("latitude")}, {v.get("longitude")}; distance: {v.get("distance_m")} m; allowed: {v.get("radius_m")} m','SmallField'),
                          Paragraph(f'<link href="{escape(url, {chr(34): "&quot;"})}">{escape(url)}</link>',styles['SmallField'])]))
        story.extend([Spacer(1,4*mm),p('Review and correction history','Heading2')])
        if not a['history']: story.append(p('No timeline was captured for this legacy report before history tracking was introduced.'))
        for event in a['history']:
            story.append(p(f'#{event["revision"]} - {event["created_at"]} - {event["actor"]}: {event["action"].replace("_"," ")}', 'SmallField'))
            ai=event['details'].get('ai_review')
            if ai:
                story.append(p(f'AI: {ai["model"]}; prompt: {ai["prompt_version"]}; images included: {ai["include_photos"]}; input revision: {ai["input_revision"]}', 'SmallField'))
                story.append(p(ai['summary'], 'SmallField'))
            after=event['details'].get('after') or {}
            story.append(p(f'Status: {after.get("status", "-")}; note: {after.get("note") or "-"}', 'SmallField'))
            for f in after.get('flags',[]):
                story.append(p(f'{f["status"]}: {f["message"]} / {f.get("resolution_note") or "No resolution note"}', 'SmallField'))
    def page_footer(canvas, document):
        canvas.saveState(); canvas.setFont(font,8); canvas.setFillColor(colors.HexColor('#536558'))
        canvas.drawString(18*mm,11*mm,'FieldMRV | Evidence and review record'); canvas.drawRightString(192*mm,11*mm,f'Page {document.page}'); canvas.restoreState()
    doc.build(story,onFirstPage=page_footer,onLaterPages=page_footer)
    return out.getvalue()


def download(project_name, rows, fmt, filename):
    if fmt not in ('csv','pdf'): abort(400, description='Choose csv or pdf.')
    content = csv_bytes(rows) if fmt == 'csv' else pdf_bytes(project_name,rows)
    return Response(content, mimetype='text/csv' if fmt == 'csv' else 'application/pdf', headers={
        'Content-Disposition': f'attachment; filename="{filename}.{fmt}"', 'Cache-Control':'no-store', 'X-Content-Type-Options':'nosniff'})


@bp.get('/projects/<project_id>/export.<fmt>')
def export_project(project_id,fmt):
    user=current_user(); pid=parse_uuid(project_id); member=membership(pid,user)
    project=db.session.get(Project,pid) or abort(404)
    q=db.session.query(Activity).filter_by(project_id=pid)
    if member.role != 'manager': q=q.filter_by(submitted_by=user.id)
    if request.args.get('status'): q=q.filter_by(status=request.args['status'])
    if request.args.get('site_id'): q=q.filter_by(site_id=parse_uuid(request.args['site_id'],'site_id'))
    return download(project.name,[activity_json(a) for a in q.order_by(Activity.received_at.desc(),Activity.id).all()],fmt,f'fieldmrv-project-{pid}')


@bp.get('/activities/<activity_id>/export.<fmt>')
def export_activity(activity_id,fmt):
    user=current_user(); a=db.session.get(Activity,parse_uuid(activity_id)) or abort(404)
    member=membership(a.project_id,user)
    if member.role != 'manager' and a.submitted_by != user.id: abort(403,description='You can only export your own reports.')
    project=db.session.get(Project,a.project_id)
    return download(project.name,[activity_json(a)],fmt,f'fieldmrv-report-{a.id}')
