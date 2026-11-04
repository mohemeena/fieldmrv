"""Exercise the actual APIs in an isolated database and score against synthetic gold labels."""
import argparse,json,tempfile,uuid,os
from pathlib import Path
from app import create_app
from app.extensions import db
from app.models import User,Project,Site,ProjectMember
from app.evidence import TEMPLATES
from werkzeug.security import generate_password_hash


def metrics(rows):
    tp=sum(r['expected_issue'] and r['detected_issue'] for r in rows)
    fp=sum(not r['expected_issue'] and r['detected_issue'] for r in rows)
    fn=sum(r['expected_issue'] and not r['detected_issue'] for r in rows)
    tn=sum(not r['expected_issue'] and not r['detected_issue'] for r in rows)
    return {'case_count':len(rows),'true_positive':tp,'false_positive':fp,'false_negative':fn,'true_negative':tn,
            'precision':tp/(tp+fp) if tp+fp else None,'recall':tp/(tp+fn) if tp+fn else None,
            'f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None}


def run(folder,output,live_ai=False,include_photos=False):
    folder=Path(folder);cases=[json.loads(line) for line in (folder/'cases.jsonl').read_text().splitlines()]
    labels=json.loads((folder/'gold-labels.json').read_text());results=[];temp=tempfile.TemporaryDirectory(prefix='fieldmrv-evaluation-')
    config={'SQLALCHEMY_DATABASE_URI':'sqlite:///'+str(Path(temp.name)/'evaluation.sqlite'),'SECRET_KEY':'synthetic-evaluation-secret',
            'TESTING':True,'AUTH_RATE_LIMIT_ENABLED':False,'AI_REVIEW_ENABLED':live_ai,'MAIL_SENDER':lambda *_:None,'INVITATION_MAIL_SENDER':lambda *_:None}
    app=create_app(config)
    if live_ai and not os.getenv('OPENAI_API_KEY'):raise RuntimeError('A configured API key is required for explicitly enabled live synthetic evaluation.')
    with app.app_context():
        db.create_all();worker=User(email='synthetic-worker@example.test',username='synthetic-worker',full_name='Synthetic worker',role='field_worker',password_hash=generate_password_hash('unused-password',method='pbkdf2:sha256'))
        manager=User(email='synthetic-manager@example.test',username='synthetic-manager',full_name='Synthetic manager',role='manager',password_hash=generate_password_hash('unused-password',method='pbkdf2:sha256'))
        db.session.add_all([worker,manager]);db.session.flush();projects={}
        for kind in TEMPLATES:
            p=Project(name='Synthetic '+kind,project_type=kind,created_by=manager.id);db.session.add(p);db.session.flush()
            site=Site(project_id=p.id,name='Synthetic site',latitude=0,longitude=0);db.session.add(site);db.session.flush()
            for u in (worker,manager):db.session.add(ProjectMember(project_id=p.id,user_id=u.id,role=u.role))
            projects[kind]=(str(p.id),str(site.id))
        db.session.commit();c=app.test_client()
        for case in cases:
            with c.session_transaction() as session:session['user_id']=str(worker.id);session['csrf_token']='evaluation'
            pid,sid=projects[case['project_type']];body={**case['body'],'project_id':pid,'site_id':sid}
            response=c.put('/activities/'+case['id'],json=body,headers={'X-CSRF-Token':'evaluation'});result=response.json
            if response.status_code not in (200,201,400):raise RuntimeError('Unexpected API error for synthetic case '+case['id']+': '+str(response.status_code))
            flags=result.get('flags',[]);ai_failure=None
            rules_detected=response.status_code==400 or any(f['status']=='open' for f in flags)
            if live_ai and response.status_code in (200,201):
                with c.session_transaction() as session:session['user_id']=str(manager.id);session['csrf_token']='evaluation'
                review=c.post('/activities/'+case['id']+'/ai-review',json={'request_id':str(uuid.uuid4()),'revision':result['review_revision'],'include_photos':include_photos},headers={'X-CSRF-Token':'evaluation'})
                if review.status_code==200:flags=review.json['activity']['flags']
                else:ai_failure=review.json.get('error','AI failed')
            expected=labels[case['id']];predicted=response.status_code==400 or any(f['status']=='open' for f in flags)
            results.append({'id':case['id'],'case':expected['case'],'project_type':case['project_type'],'expected_issue':expected['issue_expected'],
                'detected_issue':predicted,'rules_detected_issue':rules_detected,
                'ai_detected_issue':any(f.get('source')=='llm' and f['status']=='open' for f in flags),
                'http_status':response.status_code,'flag_codes':[f['rule_code'] for f in flags],'ai_failure':ai_failure})
        tp=sum(r['expected_issue'] and r['detected_issue'] for r in results);fp=sum(not r['expected_issue'] and r['detected_issue'] for r in results)
        fn=sum(r['expected_issue'] and not r['detected_issue'] for r in results);tn=sum(not r['expected_issue'] and not r['detected_issue'] for r in results)
        report={'scope':'Synthetic API benchmark only; not participant outcomes or real-world accuracy.','mode':'rules-plus-live-ai' if live_ai else 'rules-only',
                'case_count':len(results),'true_positive':tp,'false_positive':fp,'false_negative':fn,'true_negative':tn,
                'precision':tp/(tp+fp) if tp+fp else None,'recall':tp/(tp+fn) if tp+fn else None,'results':results}
        report.update(metrics(results))
        report['by_case']={case:metrics([r for r in results if r['case']==case]) for case in sorted({r['case'] for r in results})}
        report['by_project_type']={kind:metrics([r for r in results if r['project_type']==kind]) for kind in TEMPLATES}
        report['missed_cases']=[{'id':r['id'],'case':r['case'],'project_type':r['project_type']} for r in results if r['expected_issue'] and not r['detected_issue']]
        report['ai_evaluation']={'enabled':live_ai,'provider_failures':sum(bool(r['ai_failure']) for r in results),
            'additional_detections':sum(r['detected_issue'] and not r['rules_detected_issue'] for r in results),
            'note':'No live AI performance was measured.' if not live_ai else 'Report-level issue detection; any flag counts. This does not measure correctness of every finding. Provider failures remain visible.'}
        Path(output).parent.mkdir(parents=True,exist_ok=True);Path(output).write_text(json.dumps(report,indent=2))
        db.session.remove();db.engine.dispose()
    temp.cleanup();return report


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--data',default='evaluation/data');parser.add_argument('--output',default='evaluation/results/rules-baseline.json')
    parser.add_argument('--enable-live-ai',action='store_true',help='Explicitly sends synthetic cases to the configured paid API.')
    parser.add_argument('--include-photos',action='store_true');args=parser.parse_args()
    result=run(args.data,args.output,args.enable_live_ai,args.include_photos)
    print(json.dumps({key:value for key,value in result.items() if key!='results'},indent=2))
