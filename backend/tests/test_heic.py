"""Real encoded HEIC evidence: originals, EXIF, resumable uploads and private previews."""
import base64
import hashlib
import uuid
from io import BytesIO
import pytest
from PIL import Image
from test_api import client, login, setup_project, geotagged_photo
from app.media import decode_photo, display_photo
from app.photo_gps import extract_gps
from app.models import Site, Activity
from app.extensions import db


def heic(category='production',color='red'):
    source=geotagged_photo(category,color=color)
    with Image.open(BytesIO(base64.b64decode(source['base64']))) as image:
        out=BytesIO();image.save(out,format='HEIF',quality=85,exif=image.info.get('exif'))
    return {'category':category,'content_type':'image/heic','base64':base64.b64encode(out.getvalue()).decode()}


def test_heic_preserves_original_bytes_and_gps(client):
    photo=heic();raw=base64.b64decode(photo['base64']);alias={**photo,'content_type':'image/heif'}
    result,original=decode_photo(alias)
    assert result['content_type']=='image/heic' and original==raw
    assert extract_gps(raw)==((40.0,-70.0),None)
    preview,mime=display_photo(raw,'image/heic')
    assert mime=='image/jpeg' and preview.startswith(b'\xff\xd8') and preview!=raw
    assert base64.b64decode(photo['base64'])==raw


def test_heic_submission_private_preview_and_original_download(client):
    p,s=setup_project(client);headers=login(client,'farmer')
    site=db.session.get(Site,uuid.UUID(s['id']));site.latitude=40;site.longitude=-70;db.session.commit()
    photos=[heic(),heic('finished_biochar','blue')]
    body={'project_id':p['id'],'site_id':s['id'],'data':{'quantity_kg':50,'feedstock':'crop','method':'kiln','production_date':'2026-10-01'},'captured_at':'2026-10-01T12:00:00Z','photos':photos}
    response=client.put('/activities/'+str(uuid.uuid4()),json=body,headers=headers)
    assert response.status_code==201,response.json
    from app.ai_reviewer import make_input
    content,_=make_input(db.session.get(Activity,uuid.UUID(response.json['id'])),True)
    images=[item for item in content if item['type']=='input_image']
    assert len(images)==2 and all(item['image_url'].startswith('data:image/jpeg;base64,') for item in images)
    saved=response.json['photos'][0];raw=base64.b64decode(photos[0]['base64'])
    assert saved['content_type']=='image/heic' and saved['sha256']==hashlib.sha256(raw).hexdigest()
    assert saved['location_verification']['status']=='matched'
    assert client.get(saved['url']).data==raw
    preview=client.get(saved['preview_url']);assert preview.status_code==200 and preview.mimetype=='image/jpeg'
    assert preview.headers['Cache-Control']=='no-store'
    login(client,'other');assert client.get(saved['preview_url']).status_code==403
    login(client,'outsider');assert client.get(saved['preview_url']).status_code==403
    login(client,'manager');assert client.get(saved['preview_url']).status_code==200
    assert client.get(saved['url']).data==raw


def test_heic_account_draft_and_resumable_upload(client):
    p,s=setup_project(client);headers=login(client,'farmer');photo=heic()
    draft={'fields':{'project':p['id'],'site':s['id']},'photos':{'production':[photo]},'locationData':{},'pending':None}
    response=client.put('/draft',json={'revision':0,'mutation_id':str(uuid.uuid4()),'draft':draft},headers=headers)
    assert response.status_code==200,response.json
    assert client.get('/draft').json['draft']['photos']['production'][0]==photo
    raw=base64.b64decode(photo['base64'])
    uid=str(uuid.uuid4())
    meta={'id':uid,'project_id':p['id'],'category':'production','content_type':'image/heic','sha256':hashlib.sha256(raw).hexdigest(),'total_bytes':len(raw)}
    assert client.post('/uploads',json=meta,headers=headers).status_code==201
    chunk=client.put(f'/uploads/{uid}/chunks?offset=0',data=raw,headers={**headers,'Content-Type':'application/octet-stream'})
    assert chunk.status_code==200
    assert client.post(f'/uploads/{uid}/complete',headers=headers).status_code==200


def test_corrupt_heic_and_disguised_files_remain_rejected(client):
    from werkzeug.exceptions import BadRequest
    raw=b'\x00\x00\x00\x18ftypheic\x00\x00\x00\x00heicmif1'+b'not a real photo'
    with pytest.raises(BadRequest):decode_photo({'category':'production','content_type':'image/heic','base64':base64.b64encode(raw).decode()})
    with pytest.raises(BadRequest):decode_photo({**heic(),'content_type':'image/jpeg'})
