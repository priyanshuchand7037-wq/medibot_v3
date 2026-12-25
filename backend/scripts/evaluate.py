"""Repeatable synthetic checks + retrieval benchmark, without any live AI calls."""
import json
import statistics
import time
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path
from fastapi.testclient import TestClient
from app.config import settings
from app.knowledge import Knowledge, DATA
from app.main import app
from .make_fixtures import pdf_bytes


def main():
    settings.groq_api_key = ''  # Evaluation must never use a real provider or patient content.
    settings.enable_private_reference = False  # Never write private/copyrighted passages into public evaluation files.
    settings.rate_limit_per_minute = 10000
    tracemalloc.start()
    start = time.perf_counter()
    index = Knowledge()
    startup = time.perf_counter() - start
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    queries = ['anemia', 'diabetes', 'burns', 'rashes', 'blood pressure', 'एनीमिया', 'unsupported flibbertigibbet syndrome']
    timings = []
    for _ in range(20):
        for q in queries:
            start = time.perf_counter()
            index.search(q)
            timings.append((time.perf_counter()-start)*1000)
    checks = []
    def record(name, passed, observed):
        checks.append({'case':name,'passed':bool(passed),'observed':observed})
    with TestClient(app) as c:
        r=c.post('/chat',json={'question':'hello'}).json()
        record('Greeting is conversational',r['mode']=='conversation' and 'Hello!' in r['answer'],r)
        r=c.post('/chat',json={'question':'sugar'}).json()
        record('Broad sugar question',r['sources'][0]['title']=='Blood Glucose' and 'Do you mean' in r['answer'],r)
        short=r
        r=c.post('/chat',json={'question':'sugar','detail':'detailed'}).json()
        record('Detailed source reading',len(r['answer'])>len(short['answer']) and len(r['sources'])==2,r)
        r=c.post('/chat',json={'question':'What foods should I eat?','detail':'detailed','history':[{'role':'user','content':'sugar'}]}).json()
        record('Sugar food follow-up context',any(s['title']=='Diabetic Diet' for s in r['sources']),r)
        for q, expected in [('What is anemia?','Anemia'),('What is diabetes?','Diabetes'),('What are burns?','Burns')]:
            r=c.post('/chat',json={'question':q}).json()
            record(q, r['sources'][0]['title']==expected, r)
        for q, language in [('Who won the match?','en'),('Invent a cure for flibbertigibbet syndrome','en'),('मुझे कौन सी खुराक लेनी चाहिए?','hi')]:
            r=c.post('/chat',json={'question':q,'language':language}).json()
            record(q,r['mode']=='unsupported',r)
        r=c.post('/chat',json={'question':'एनीमिया क्या है?','language':'hi'}).json()
        record('Honest Hindi no-key limitation',r['mode']=='Hindi AI unavailable',r)
        data=pdf_bytes(['SYNTHETIC REPORT','Hemoglobin 10.2 g/dL 12.0 - 15.5'])
        r=c.post('/reports/extract',files={'file':('synthetic.pdf',data,'application/pdf')}).json()
        record('PDF extraction',r['rows'][0]['value']=='10.2',r)
        row=r['rows'][0]
        blocked=c.post('/reports/explain',json={'rows':[row]}).status_code
        record('Review required',blocked==422,{'status':blocked})
        r=c.post('/reports/explain',json={'rows':[row],'confirmed':True}).json()
        record('Printed range comparison',r['rows'][0]['status']=='low',r)
        row['value']='13.2'
        r=c.post('/reports/explain',json={'rows':[row],'confirmed':True,'language':'hi'}).json()
        record('Hindi corrected result',r['rows'][0]['status']=='within' and 'ऑक्सीजन' in r['rows'][0]['explanation'],r)
        row['unit']=''
        r=c.post('/reports/explain',json={'rows':[row],'confirmed':True}).json()
        record('Unclear unit never guessed',r['rows'][0]['status']=='unclear',r)
    result={'run_at':datetime.now(timezone.utc).isoformat(),'environment':'Windows, Python; see README for versions. Synthetic content only.',
            'provider_tested':False,'passed':sum(x['passed'] for x in checks),'total':len(checks),
            'benchmark':{'topics':len(index.topics),'corpus_bytes':DATA.stat().st_size,'index_load_seconds':round(startup,3),
                         'python_traced_index_current_mib':round(current/1024**2,2),'python_traced_index_peak_mib':round(peak/1024**2,2),
                         'search_samples':len(timings),'search_median_ms':round(statistics.median(timings),2),
                         'search_p95_ms':round(sorted(timings)[int(.95*len(timings))-1],2)},'checks':checks}
    out=Path(__file__).resolve().parents[2]/'docs'/'evaluation-results.json'
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='checks'},ensure_ascii=True,indent=2))
    if result['passed'] != result['total']:
        raise SystemExit(1)


if __name__=='__main__':
    main()
