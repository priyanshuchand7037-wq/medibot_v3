import json
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.config import settings
from app.references import private_enabled
from scripts.make_fixtures import pdf_bytes


@pytest.fixture
def reference_config(tmp_path, monkeypatch):
    # Synthetic reference ONLY. The user's book and index must never become CI fixtures.
    data={'title':'SYNTHETIC PRIVATE REFERENCE','publisher':'Synthetic fixture','published_year':2002,
          'pdf_pages':1,'indexed_at':'2026-12-13T00:00:00+00:00','rights':'Synthetic test content',
          'chunks':[{'id':'gale-v1-synthetic','entry':'Asthma','section':'Definition','pdf_page':1,
                     'printed_page':'1','text':'SYNTHETIC REFERENCE FIXTURE. This is intentionally artificial background text for testing citation routing and the private-reference boundary.'}]}
    path=tmp_path/'gale-v1.json'
    path.write_text(json.dumps(data),encoding='utf-8')
    path.with_suffix('.pdf').write_bytes(pdf_bytes(['SYNTHETIC PRIVATE REFERENCE FIXTURE']))
    monkeypatch.setattr(settings,'private_reference_index',str(path))
    monkeypatch.setattr(settings,'enable_private_reference',True)
    monkeypatch.setattr(settings,'deployment_mode','private-local')
    monkeypatch.setattr(settings,'groq_api_key','')
    monkeypatch.setattr(settings,'rate_limit_per_minute',10000)
    monkeypatch.delenv('RENDER',raising=False)
    return path


def test_private_book_retrieval_citation_and_page(reference_config):
    with TestClient(app) as client:
        assert client.get('/health').json()['private_reference']['enabled']
        result=client.post('/chat',json={'question':'What is asthma?','detail':'detailed'}).json()
        book=next(s for s in result['sources'] if s.get('source_type')=='book')
        assert book['pdf_page']==1 and book['published_year']==2002
        assert 'SYNTHETIC' in book['summary']
        page=client.get(book['url'])
        assert page.status_code==200 and page.content.startswith(b'%PDF')
        assert page.headers['cache-control']=='no-store'
        assert client.get('/references/gale/pages/9999').status_code==404


def test_book_passages_reach_provider_only_with_consent(reference_config,monkeypatch):
    monkeypatch.setattr(settings,'groq_api_key','test-only-key')
    observed=[]
    async def fake(payload,**kwargs):
        observed.append(payload)
        return {'answer':'### Synthetic answer\n\n- Background from the synthetic reference.',
                'source_ids':[s['id'] for s in payload['sources']]}
    monkeypatch.setattr('app.main.generate',fake)
    with TestClient(app) as client:
        client.post('/chat',json={'question':'asthma'})
        assert not observed
        client.post('/chat',json={'question':'asthma','consent':True})
        assert all(s.get('source_type')!='book' for s in observed[-1]['sources'])
        result=client.post('/chat',json={'question':'asthma','consent':True,'book_consent':True}).json()
        book=next(s for s in observed[-1]['sources'] if s.get('source_type')=='book')
        assert book['published_year']==2002 and book['pdf_page']==1
        assert any(s.get('source_type')=='book' for s in result['sources'])


@pytest.mark.parametrize('public_mode',['public','render'])
def test_private_reference_never_enabled_in_public_mode(reference_config,monkeypatch,public_mode):
    if public_mode=='public':
        monkeypatch.setattr(settings,'deployment_mode','public')
    else:
        monkeypatch.setenv('RENDER','true')
    assert not private_enabled()
    with TestClient(app) as client:
        assert not client.get('/health').json()['private_reference']['enabled']
        assert client.get('/references/gale/pages/1').status_code==404
        assert all(s.get('source_type')!='book' for s in client.get('/sources?q=asthma').json())


def test_book_cannot_support_unrelated_topic(reference_config):
    from app.references import PrivateReference
    book=PrivateReference(reference_config)
    assert book.search('Who won the football match?')==[]


def test_general_term_does_not_match_unrequested_rare_subtype(reference_config):
    from app.references import PrivateReference
    data=json.loads(reference_config.read_text())
    data['chunks'][0]['entry']='Aplastic anemia'
    reference_config.write_text(json.dumps(data))
    book=PrivateReference(reference_config)
    assert book.search('What is anemia?')==[]
    assert book.search('What is aplastic anemia?')


def test_definition_question_prefers_definition_over_incidental_statistics(reference_config):
    from app.references import PrivateReference
    data=json.loads(reference_config.read_text())
    data['chunks'].append({**data['chunks'][0],'id':'synthetic-statistics','section':'Description',
                           'pdf_page':2,'text':'Asthma asthma asthma asthma. Synthetic old statistics only.'})
    reference_config.write_text(json.dumps(data))
    assert PrivateReference(reference_config).search('What is asthma?')[0]['section']=='Definition'


def test_revoking_book_consent_omits_previous_assistant_text(reference_config,monkeypatch):
    monkeypatch.setattr(settings,'groq_api_key','test-only-key')
    observed=[]
    async def fake(payload,**kwargs):
        observed.append(payload)
        return {'answer':'Synthetic public answer','source_ids':[payload['sources'][0]['id']]}
    monkeypatch.setattr('app.main.generate',fake)
    with TestClient(app) as client:
        client.post('/chat',json={'question':'asthma','consent':True,'book_consent':False,
                                 'history':[{'role':'assistant','content':'SYNTHETIC PRIVATE BACKGROUND'}]})
    assert observed and observed[0]['history']==[]


def test_report_ai_combines_public_and_book_only_with_permission(reference_config,monkeypatch):
    data=json.loads(reference_config.read_text())
    data['chunks'][0]['entry']='Hemoglobin'
    reference_config.write_text(json.dumps(data))
    monkeypatch.setattr(settings,'groq_api_key','test-only-key')
    observed=[]
    async def fake(payload,**kwargs):
        observed.append(payload)
        return {'answer':'SYNTHETIC report explanation','source_ids':[s['id'] for s in payload['sources']]}
    monkeypatch.setattr('app.main.generate',fake)
    body={'rows':[{'name':'Hemoglobin','value':'10.2','unit':'g/dL','reference':'12 - 15.5'}], 'confirmed':True,'consent':True}
    with TestClient(app) as client:
        client.post('/reports/explain',json=body)
        assert all(s.get('source_type')!='book' for s in observed[-1]['sources'])
        result=client.post('/reports/explain',json={**body,'book_consent':True}).json()
        assert result['rows'][0]['status']=='low'
        assert any(s.get('source_type')=='book' for s in observed[-1]['sources'])
        assert any(s.get('source_type')!='book' for s in observed[-1]['sources'])


def test_photo_ai_uses_detailed_public_and_relevant_book_context(reference_config,monkeypatch):
    from pathlib import Path
    monkeypatch.setattr(settings,'groq_api_key','test-only-key')
    observed=[]
    async def fake(payload,*args,**kwargs):
        observed.append(payload)
        return {'answer':'SYNTHETIC cautious photo education','source_ids':[s['id'] for s in payload['sources']]}
    monkeypatch.setattr('app.main.generate',fake)
    image=(Path(__file__).parent/'fixtures'/'synthetic-image.png').read_bytes()
    with TestClient(app) as client:
        result=client.post('/skin',files={'file':('fixture.png',image,'image/png')},data={'symptoms':'asthma fixture','consent':'true','book_consent':'true'})
    assert result.status_code==200
    assert observed[0]['detail']=='detailed'
    assert any(s.get('source_type')=='book' for s in observed[0]['sources'])
