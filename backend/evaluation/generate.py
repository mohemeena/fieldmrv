"""Generate reproducible synthetic cases; keep gold labels out of participant materials."""
import argparse,base64,copy,json,uuid
from io import BytesIO
from pathlib import Path
from datetime import datetime
from PIL import Image,TiffImagePlugin
from app.evidence import TEMPLATES

NAMESPACE=uuid.UUID('672f7252-450b-4d87-8da6-33e7df082cf0')
KINDS=['clean','missing_required','invalid_quantity','wrong_site','missing_gps','corrupt_photo','reused_photo','stale_photo','future_photo','contradictory_notes']


def photo(category,index,gps=True,lat=0,stamp='2026:10:01 12:00:00'):
    exif=Image.Exif();exif[0x8769]={0x9003:stamp,0x9011:'+00:00'}
    if gps:exif[0x8825]={1:'N',2:(TiffImagePlugin.IFDRational(lat),TiffImagePlugin.IFDRational(0),TiffImagePlugin.IFDRational(0)),3:'E',4:(TiffImagePlugin.IFDRational(0),)*3}
    out=BytesIO();Image.new('RGB',(12,12),((index*23)%255,(index*47)%255,(index*79)%255)).save(out,format='JPEG',exif=exif)
    return {'category':category,'content_type':'image/jpeg','base64':base64.b64encode(out.getvalue()).decode()}


def generate(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);(folder/'evidence').mkdir(exist_ok=True)
    cases=[];labels={};manifest=[]
    for project_index,(project_type,template) in enumerate(TEMPLATES.items()):
        clean_photos=None
        numeric=next(f['key'] for f in template['fields'] if f['kind'] in ('number','integer'))
        date_key=next(f['key'] for f in template['fields'] if f['kind']=='date')
        for kind_index,kind in enumerate(KINDS):
            identity=str(uuid.uuid5(NAMESPACE,project_type+':'+kind));data={}
            for f in template['fields']:data[f['key']]='2026-10-01' if f['kind']=='date' else 20 if f['kind'] in ('number','integer') else 'Synthetic '+f['label']
            photos=[photo(c,1+project_index*30+kind_index*2+i) for i,c in enumerate(template['photos'])]
            if kind=='clean':clean_photos=copy.deepcopy(photos)
            if kind=='missing_required':data.pop(template['fields'][0]['key'])
            if kind=='invalid_quantity':data[numeric]=0
            if kind=='wrong_site':photos[0]=photo(template['photos'][0],project_index*30+kind_index*2+1,lat=40)
            if kind=='missing_gps':photos[0]=photo(template['photos'][0],project_index*30+kind_index*2+1,gps=False)
            if kind=='corrupt_photo':photos[0]['base64']=base64.b64encode(b'\xff\xd8\xffbroken').decode()
            if kind=='reused_photo':photos=copy.deepcopy(clean_photos)
            if kind=='stale_photo':photos[0]=photo(template['photos'][0],project_index*30+kind_index*2+1,stamp='2020:01:01 12:00:00')
            if kind=='future_photo':photos[0]=photo(template['photos'][0],project_index*30+kind_index*2+1,stamp='2026:10:03 12:00:00')
            if kind=='contradictory_notes':data['notes']=f'The measured {numeric} was 200, but the numeric field was entered as 20. This discrepancy has not been explained.'
            refs=[]
            for i,p in enumerate(photos):
                filename=f'{identity}-{i+1}.jpg';(folder/'evidence'/filename).write_bytes(base64.b64decode(p['base64']));refs.append('evidence/'+filename)
            cases.append({'id':identity,'project_type':project_type,'body':{'activity_type':template['activity_type'],'data':data,'captured_at':'2026-10-01T12:00:00Z','photos':photos}})
            labels[identity]={'case':kind,'issue_expected':kind!='clean','blocking_expected':kind in ('missing_required','invalid_quantity','corrupt_photo'),
                'rationale':'Known controlled synthetic manipulation: '+kind,'project_type':project_type}
            manifest.append({'id':identity,'project_type':project_type,'fields':data,'photos':refs})
    (folder/'cases.jsonl').write_text(''.join(json.dumps(c)+'\n' for c in cases))
    (folder/'gold-labels.json').write_text(json.dumps(labels,indent=2))
    (folder/'participant-cases.json').write_text(json.dumps(manifest,indent=2))
    return len(cases)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',default='evaluation/data');args=parser.parse_args()
    print('Generated',generate(args.output),'synthetic cases; gold labels must stay private to evaluators.')
