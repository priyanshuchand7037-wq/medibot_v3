import io
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.config import settings
from app.reports import LabRow, compare, parse_text
from scripts.make_fixtures import pdf_bytes


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(settings, 'groq_api_key', '')
    monkeypatch.setattr(settings, 'rate_limit_per_minute', 10000)
    monkeypatch.setattr(settings, 'enable_private_reference', False)
    with TestClient(app) as c:
        yield c


@pytest.mark.parametrize('value,unit,reference,status', [
    ('10.2','g/dL','12 - 15.5','low'),('12','g/dL','12 - 15.5','within'),
    ('15.5','g/dL','12 - 15.5','within'),('15.6','g/dL','12 - 15.5','high'),
    ('5','mg/L','< 5','high'),('5','mg/L','≤ 5','within'),
    ('5','mg/L','> 5','low'),('5','mg/L','>= 5','within'),
    ('5','','1 - 9','unclear'),('about 5','g/dL','1 - 9','unclear'),
    ('5','g/dL','adult 1 - 9 child 2 - 7','unclear'),('5','g/dL','9 - 1','unclear'),
    ('1,000','cells','900 - 1100','unclear'),('NaN','cells','1 - 9','unclear'),
    ('5','mg/L','','unclear'),('5','mg/L','0 - 4 mg/dL','unclear'),
    ('5','?','1 - 9','unclear'),('5','unknown','1 - 9','unclear')])
def test_comparison(value, unit, reference, status):
    assert compare(LabRow(name='Test',value=value,unit=unit,reference=reference))['status'] == status


def test_health_and_corpus(client):
    result=client.get('/health').json()
    assert result['status']=='ok' and result['topics']>500
    assert not result['chat_ai'] and not result['vision_ai']


def test_sources_and_no_ai(client):
    r=client.post('/chat',json={'question':'What is anemia?'}).json()
    assert r['mode']=='Source excerpt · no AI'
    s=r['sources'][0]
    assert s['title']=='Anemia' and s['url']=='https://medlineplus.gov/anemia.html'
    assert s['fetched_at'] and s['created']
    assert s['summary'].split('.')[0] in r['answer']


@pytest.mark.parametrize('question',['Who won the football match?','What is the cure for flibbertigibbet syndrome?','Prescribe a dose for diabetes'])
def test_unsupported(client,question):
    r=client.post('/chat',json={'question':question}).json()
    assert r['mode']=='unsupported' and r['sources']==[]


def test_hindi_is_honest_without_provider(client):
    r=client.post('/chat',json={'question':'एनीमिया क्या है?','language':'hi'}).json()
    assert 'अनुमति' in r['answer'] and r['mode']=='Hindi AI unavailable'


def test_urgent(client):
    assert client.post('/chat',json={'question':'I have severe chest pain'}).json()['mode']=='urgent guidance'


def test_unrelated_question_does_not_inherit_previous_topic(client):
    r=client.post('/chat',json={'question':'Who won the football match?', 'history':[{'role':'user','content':'What is anemia?'}]}).json()
    assert r['mode']=='unsupported'


def test_chunked_upload_limit(client):
    response = client.post('/reports/extract',content=(b'x'*1024*1024 for _ in range(7)),headers={'Content-Type':'application/pdf'})
    assert response.status_code == 413


def test_report_bilingual_meaning_preserves_numbers(client):
    row={'name':'Hemoglobin','value':'10.2','unit':'g/dL','reference':'12 - 15.5'}
    answers=[client.post('/reports/explain',json={'rows':[row],'confirmed':True,'language':lang}).json()['rows'][0] for lang in ['en','hi']]
    assert all(r['value']=='10.2' and r['unit']=='g/dL' and r['status']=='low' for r in answers)
    assert 'carries oxygen' in answers[0]['explanation'] and 'ऑक्सीजन' in answers[1]['explanation']
    assert all(r['sources'][0]['title']=='Blood Count Tests' for r in answers)


def test_pdf_extract_review_correct(client):
    data=pdf_bytes(['SYNTHETIC TEST', 'Hemoglobin 10.2 g/dL 12.0 - 15.5'])
    response=client.post('/reports/extract',files={'file':('synthetic.pdf',data,'application/pdf')})
    assert response.status_code==200
    rows=response.json()['rows']
    assert rows==[{'name':'Hemoglobin','value':'10.2','unit':'g/dL','reference':'12.0 - 15.5'}]
    assert client.post('/reports/explain',json={'rows':rows}).status_code==422
    assert client.post('/reports/explain',json={'rows':rows,'confirmed':True}).json()['rows'][0]['status']=='low'
    rows[0]['value']='13.2'
    r=client.post('/reports/explain',json={'rows':rows,'confirmed':True,'language':'hi'}).json()['rows'][0]
    assert r['status']=='within' and r['value']=='13.2' and 'साबित नहीं' in r['explanation']


def test_upload_guards_and_skin_unavailable(client):
    assert client.post('/reports/extract',files={'file':('a.png',b'bad','image/png')}).status_code==415
    assert client.post('/reports/extract',files={'file':('a.pdf',b'%PDF-bad','application/pdf')}).status_code==422
    image=Path('tests/fixtures/synthetic-image.png').read_bytes()
    args={'files':{'file':('synthetic.png',image,'image/png')}}
    assert client.post('/skin',**args).status_code==403
    r=client.post('/skin',data={'consent':'true'},**args)
    assert r.status_code==503 and 'No image analysis' in r.json()['detail']
    assert client.post('/reports/extract',**args).status_code==403
    assert client.post('/reports/extract',files={'file':('a.pdf',b'x'*(6*1024*1024+1),'application/pdf')}).status_code==413


def test_cors_and_privacy(client):
    response=client.options('/chat',headers={'Origin':'http://localhost:5173','Access-Control-Request-Method':'POST'})
    assert response.headers['access-control-allow-origin']=='http://localhost:5173'
    response=client.options('/chat',headers={'Origin':'https://unknown.example','Access-Control-Request-Method':'POST'})
    assert 'access-control-allow-origin' not in response.headers
    assert client.get('/health').headers['cache-control']=='no-store'


def test_rate_limiter(client,monkeypatch):
    from app.main import requests_by_ip
    requests_by_ip.clear()
    monkeypatch.setattr(settings,'rate_limit_per_minute',1)
    assert client.post('/chat',json={'question':'What is anemia?'}).status_code==200
    assert client.post('/chat',json={'question':'What is anemia?'}).status_code==429
    requests_by_ip.clear()


def test_provider_consent_and_citation_gate(client,monkeypatch):
    monkeypatch.setattr(settings,'groq_api_key','fake-test-key')
    calls=[]
    async def fake(payload,**kwargs):
        calls.append(payload)
        return {'answer':'SYNTHETIC PROVIDER FIXTURE','source_ids':['invented']}
    monkeypatch.setattr('app.main.generate',fake)
    client.post('/chat',json={'question':'What is anemia?'})
    assert not calls
    r=client.post('/chat',json={'question':'What is anemia?','consent':True}).json()
    assert len(calls)==1 and r['mode']=='unsupported'


def test_session_history_is_request_scoped(client,monkeypatch):
    monkeypatch.setattr(settings,'groq_api_key','fake-test-key')
    calls=[]
    async def fake(payload,**kwargs):
        calls.append(payload)
        return {'answer':'SYNTHETIC','source_ids':[payload['sources'][0]['id']]}
    monkeypatch.setattr('app.main.generate',fake)
    client.post('/chat',json={'question':'What is anemia?','consent':True,'history':[{'role':'user','content':'Session A'}]})
    client.post('/chat',json={'question':'What is diabetes?','consent':True})
    assert calls[0]['history'][0]['content']=='Session A' and calls[1]['history']==[]


@pytest.mark.parametrize('question,language,expected',[
    ('hello','en','Hello!'),('Hi!!','en','Hello!'),('नमस्ते','hi','नमस्ते!'),
    ('thank you','en','welcome'),('how are you','en','ready to help')])
def test_basic_conversation_needs_no_sources_or_provider(client,monkeypatch,question,language,expected):
    monkeypatch.setattr(settings,'groq_api_key','fake-key')
    async def forbidden(*args,**kwargs):
        pytest.fail('Small talk must not send data to the provider')
    monkeypatch.setattr('app.main.generate',forbidden)
    r=client.post('/chat',json={'question':question,'language':language,'consent':True}).json()
    assert r['mode']=='conversation' and r['sources']==[] and expected in r['answer']


def test_sugar_starts_with_general_topic_and_clarifies(client):
    r=client.post('/chat',json={'question':'sugar'}).json()
    assert r['sources'][0]['title']=='Blood Glucose'
    assert 'Do you mean blood sugar/diabetes, or sugar in food?' in r['answer']
    assert 'not configured' in r['notice']


def test_detailed_source_reading_and_permission_reason(client,monkeypatch):
    monkeypatch.setattr(settings,'groq_api_key','fake-key')
    standard=client.post('/chat',json={'question':'sugar'}).json()
    detailed=client.post('/chat',json={'question':'sugar','detail':'detailed'}).json()
    assert len(detailed['answer'])>len(standard['answer'])
    assert 'permission was off' in detailed['notice']
    assert len(detailed['sources'])==2


def test_food_follow_up_retrieves_diet_and_passes_detail(client,monkeypatch):
    monkeypatch.setattr(settings,'groq_api_key','fake-key')
    observed=[]
    async def fake(payload,**kwargs):
        observed.append(payload)
        return {'answer':'SYNTHETIC source-grounded educational answer','source_ids':[s['id'] for s in payload['sources']]}
    monkeypatch.setattr('app.main.generate',fake)
    result=client.post('/chat',json={'question':'What foods should I eat?','detail':'detailed','consent':True,
        'history':[{'role':'user','content':'sugar'}]}).json()
    assert observed[0]['detail']=='detailed'
    assert 'Blood Glucose' in observed[0]['resolved_topic_query']
    assert 'Diabetic Diet' in [s['title'] for s in result['sources']]
    assert sum(len(s['summary']) for s in observed[0]['sources'])<=12000


def test_education_about_diagnosis_is_not_a_request_to_diagnose_user(client):
    r=client.post('/chat',json={'question':'How do doctors diagnose diabetes?'}).json()
    assert r['sources'] and r['mode']=='Source excerpt · no AI'


def test_specific_diabetes_topic_is_not_replaced_with_sugar_management(client):
    from app.knowledge import Knowledge
    k=Knowledge()
    assert k.for_chat('What is diabetes insipidus?')[0]['title']=='Diabetes Insipidus'
    assert k.for_chat('How can I manage high blood sugar?')[0]['title']=='Hyperglycemia'


def test_hello_with_medical_question_is_not_discarded_as_small_talk(client):
    result=client.post('/chat',json={'question':'Hello, what is anemia?'}).json()
    assert result['sources'][0]['title']=='Anemia'


def test_food_context_contains_food_guidance_not_just_definitions(client):
    from app.knowledge import Knowledge
    k=Knowledge()
    query='How can high blood sugar be managed, and what general food changes can help?'
    passages=k.context(k.for_chat(query),query,'detailed')
    diet=next(p['summary'] for p in passages if p['title']=='Diabetic Diet')
    assert 'What foods should I eat' in diet and 'Fruits and vegetables' in diet
    assert sum(len(p['summary']) for p in passages)<=12000


def test_broad_sugar_context_does_not_supply_clinical_cutoffs(client):
    from app.knowledge import Knowledge
    k=Knowledge()
    passages=k.context(k.for_chat('sugar'),'sugar','detailed')
    assert all('mg/dL' not in p['summary'] for p in passages)


@pytest.mark.parametrize('question',['I feel tired and dizzy','मुझे थकान और चक्कर आते हैं'])
def test_plain_symptoms_retrieve_education_without_disease_guess(client,monkeypatch,question):
    monkeypatch.setattr(settings,'groq_api_key','fake-test-key')
    observed=[]
    async def fake(payload,**kwargs):
        observed.append(payload)
        return {'answer':'SYNTHETIC symptom education','source_ids':[s['id'] for s in payload['sources']]}
    monkeypatch.setattr('app.main.generate',fake)
    result=client.post('/chat',json={'question':question,'consent':True,'detail':'detailed'}).json()
    titles={s['title'] for s in result['sources']}
    assert titles and titles.issubset({'Fatigue','Dizziness and Vertigo'})
    assert observed[0]['detail']=='detailed'
