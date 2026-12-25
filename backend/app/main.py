import io
import json
import re
import time
import warnings
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader, PdfWriter
from starlette.concurrency import run_in_threadpool

from .config import settings
from .knowledge import Knowledge, DATA
from .reports import LabRow, compare, parse_text
from .provider import generate
from .education import education
from .limits import BodyLimitMiddleware
from .conversation import small_talk, retrieval_query, is_broad_sugar, symptom_topics
from .references import PrivateReference, private_enabled
from . import database, auth, history
from pymongo.errors import PyMongoError

knowledge = None
private_reference = None


@asynccontextmanager
async def lifespan(app):
    global knowledge, private_reference
    if not DATA.exists():
        from scripts.update_knowledge import main
        await run_in_threadpool(main)
    knowledge = Knowledge()
    private_reference = None
    if private_enabled():
        try:
            private_reference = PrivateReference()
        except (OSError, ValueError, KeyError):
            pass  # Public knowledge remains available; health exposes the missing local index.
    await database.connect(app)
    try:
        yield
    finally:
        await database.close(app)


app = FastAPI(title='Medibot V3', lifespan=lifespan)
from .care import router as care_router
app.include_router(care_router)
app.include_router(auth.router)
app.include_router(history.router)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip().rstrip('/') for o in settings.cors_origins.split(',') if o.strip()],
                   allow_methods=['GET', 'POST'], allow_headers=['Content-Type', 'X-CSRF-Token'], allow_credentials=True)
app.add_middleware(BodyLimitMiddleware, limit=settings.max_upload_mb * 1024 * 1024 + 100_000)
requests_by_ip = defaultdict(deque)


@app.exception_handler(PyMongoError)
async def database_error(request, error):
    return JSONResponse({'detail': 'Account storage is unavailable. Try later; no successful save is claimed.'}, 503, headers={'Cache-Control':'no-store'})


@app.exception_handler(RequestValidationError)
async def validation_error(request, error):
    # Pydantic's default errors include submitted values, potentially passwords.
    return JSONResponse({'detail': 'Please check the submitted fields.', 'errors': [
        {'field': '.'.join(str(p) for p in e['loc'][1:]), 'message': e['msg']} for e in error.errors()
    ]}, 422, headers={'Cache-Control':'no-store'})


@app.middleware('http')
async def privacy_and_limits(request: Request, call_next):
    care_request = request.url.path in ('/care/nearby', '/care/photo')
    if request.method == 'POST' or care_request:
        try:
            size = int(request.headers.get('content-length', '0'))
        except ValueError:
            return JSONResponse({'detail': 'Invalid request size.'}, 400)
        if size > settings.max_upload_mb * 1024 * 1024 + 100_000:
            return JSONResponse({'detail': 'Upload too large. Maximum 6 MB.'}, 413)
        now = time.monotonic()
        # In-memory, bounded abuse control; no request body or raw IP is logged.
        key = (auth.client_address(request), 'photos' if request.url.path=='/care/photo' else 'requests')
        if len(requests_by_ip) > 5000:
            requests_by_ip.clear()
        bucket = requests_by_ip[key]
        while bucket and bucket[0] < now - 60:
            bucket.popleft()
        if len(bucket) >= settings.rate_limit_per_minute * (3 if request.url.path=='/care/photo' else 1):
            return JSONResponse({'detail': 'Too many requests. Please wait a minute.'}, 429)
        bucket.append(now)
    response = await call_next(request)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


@app.get('/health')
def health(request: Request):
    return {'status': 'ok', 'topics': len(knowledge.topics), 'knowledge': knowledge.meta,
            'accounts': auth.ready(request), 'database_connected': getattr(request.app.state,'database',None) is not None,
            'chat_ai': bool(settings.groq_api_key), 'vision_ai': bool(settings.groq_api_key and settings.groq_vision_model),
            'private_reference': {'enabled': bool(private_enabled() and private_reference),
                                  'title': private_reference.meta['title'] if private_enabled() and private_reference else None,
                                  'passages': len(private_reference.chunks) if private_enabled() and private_reference else 0}}


@app.get('/references/gale/pages/{page_number}')
def reference_page(page_number: int):
    if not private_enabled() or private_reference is None:
        raise HTTPException(404, 'Private reference is unavailable on this deployment.')
    pdf = private_reference.path.with_suffix('.pdf')
    if not pdf.exists() or not 1 <= page_number <= private_reference.meta['pdf_pages']:
        raise HTTPException(404, 'Reference page not found.')
    with pdf.open('rb') as stream:
        reader = PdfReader(stream)
        writer = PdfWriter()
        writer.add_page(reader.pages[page_number-1])
        output = io.BytesIO()
        writer.write(output)
    return Response(output.getvalue(), media_type='application/pdf', headers={'Content-Disposition': f'inline; filename="gale-v1-page-{page_number}.pdf"'})


@app.get('/sources')
def sources(q: str = ''):
    if len(q) > 500:
        raise HTTPException(422, 'Search too long')
    found = knowledge.search(q)
    if private_enabled() and private_reference is not None:
        found += private_reference.search(q)
    return found


class Message(BaseModel):
    role: Literal['user', 'assistant']
    content: str = Field(max_length=2500)


class Chat(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    language: Literal['en', 'hi'] = 'en'
    consent: bool = False
    book_consent: bool = False
    detail: Literal['standard', 'detailed'] = 'standard'
    history: list[Message] = Field(default_factory=list, max_length=8)
    conversation_id: str | None = Field(default=None, max_length=36)


UNSUPPORTED = {
 'en': 'I couldn’t find enough support in the approved summaries to answer that. Could you name the health topic or test you want to understand? A clinician can help with individual treatment decisions.',
 'hi': 'स्वीकृत जानकारी में इस सवाल का पर्याप्त आधार नहीं मिला। आप किस स्वास्थ्य विषय या जाँच के बारे में जानना चाहते हैं? व्यक्तिगत इलाज के लिए डॉक्टर से बात करें।'}
EMERGENCY = {
 'en': 'These symptoms may need urgent human care. If you have severe chest pain, trouble breathing, heavy bleeding, or feel in immediate danger, contact your local emergency service now. Do not wait for this chat.',
 'hi': 'इन लक्षणों में तुरंत चिकित्सा सहायता की ज़रूरत हो सकती है। सीने में तेज़ दर्द, साँस लेने में परेशानी, बहुत खून बहने या तुरंत खतरे में स्थानीय आपातकालीन सेवा से अभी संपर्क करें। चैट का इंतज़ार न करें।'}


def urgent(text):
    return bool(re.search(r'(severe chest pain|can.?t breathe|cannot breathe|trouble breathing|heavy bleeding|सीने में तेज|साँस लेने में परेशानी)', text, re.I))


@app.post('/chat')
async def chat(body: Chat, request: Request):
    current = await auth.session(request, optional=True)
    if current:
        auth.csrf(request, current)
    if body.conversation_id:
        if not current:
            raise HTTPException(401, 'Sign in to continue a saved conversation.')
        await history.owned(request, body.conversation_id, current['user'])
    result = await chat_answer(body)
    if current and current['user'].get('history_enabled'):
        try:
            cid, notice = await history.append_turn(request, current['user'], body.conversation_id, body.question, result, body.language)
            result.update({'conversation_id': cid, 'history_saved': bool(cid)})
            if notice:result['history_notice'] = notice
        except PyMongoError:
            result['history_notice'] = 'Your answer is ready, but history could not be saved. It remains in this tab.'
    return result


async def chat_answer(body: Chat):
    if urgent(body.question):
        return {'answer': EMERGENCY[body.language], 'sources': [], 'mode': 'urgent guidance'}
    social = small_talk(body.question, body.language)
    if social:
        return {'answer': social, 'sources': [], 'mode': 'conversation'}
    query = retrieval_query(body.question, body.history, knowledge)
    found = knowledge.for_chat(query)
    if not found:
        titles=symptom_topics(body.question)
        found=[knowledge.source(t) for t in knowledge.topics if t['title'] in titles][:4]
    if private_enabled() and private_reference is not None:
        book = private_reference.search(query, 2)
        # Current public guidance comes first; older private background stays distinguishable.
        found = found[:1] + book[:1] + found[1:3] + book[1:]
    if re.search(r'\b(dose|dosage|prescribe)\b|diagnose\s+(?:me|my)|खुराक|मेरा निदान', body.question, re.I):
        found = []
    if not found:
        return {'answer': UNSUPPORTED[body.language], 'sources': [], 'mode': 'unsupported'}
    provider_sources = [s for s in found if s.get('source_type') != 'book' or body.book_consent]
    if body.consent and settings.groq_api_key and provider_sources:
        result = await generate({'question': body.question, 'language': body.language, 'detail': body.detail,
                                 'broad_sugar_question': is_broad_sugar(body.question),
                                 'resolved_topic_query': query,
                                 'history': [{'role': m.role, 'content': m.content[:1000]} for m in body.history[-6:]
                                             if not private_enabled() or body.book_consent or m.role == 'user'],
                                 'sources': knowledge.context(provider_sources, query, body.detail)})
        cited = [s for s in provider_sources if s['id'] in result['source_ids']]
        if not cited:
            return {'answer': UNSUPPORTED[body.language], 'sources': [], 'mode': 'unsupported'}
        response = {'answer': result['answer'], 'sources': cited, 'mode': 'AI · source grounded'}
        if any(s.get('source_type')=='book' for s in found) and not body.book_consent:
            response['notice'] = 'This AI answer used MedlinePlus only. The private book stayed local because separate book-sharing permission is off.'
        return response
    if body.language == 'hi':
        return {'answer': 'हिंदी में पूरा उत्तर देने के लिए AI सेवा और आपकी अनुमति चाहिए। नीचे मूल अंग्रेज़ी स्रोत उपलब्ध हैं। अभी कोई सवाल बाहरी AI सेवा को नहीं भेजा गया है।',
                'sources': found[:1], 'mode': 'Hindi AI unavailable' }
    sentences = re.split(r'(?<=[.!?])\s+', found[0]['summary'])[:3]
    excerpt = ' '.join(sentences)
    cited = found[:1]
    if body.detail == 'detailed':
        passages = knowledge.context(found[:2], query, 'standard')
        excerpt = '\n\n'.join(s['title'] + '\n' + s['summary'] for s in passages)
        cited = found[:2]
    follow_up = ('Do you mean blood sugar/diabetes, or sugar in food? Would you like to understand tests or general management?' if is_broad_sugar(body.question)
                 else 'What would you like to understand about this topic?')
    label = 'From the reference sources:' if any(s.get('source_type') == 'book' for s in cited) else 'From the MedlinePlus summary:'
    return {'answer': label + '\n\n' + excerpt + '\n\n' + follow_up,
            'sources': cited, 'mode': 'Source excerpt · no AI',
            'notice': ('Book passages stayed local. Separate book-sharing permission is required before an external AI can use them.' if body.consent and not provider_sources else
                       'External AI permission was off for this answer. Turn it on below and ask again for an AI explanation.' if settings.groq_api_key else
                       'Live AI was not configured for this answer. These are original source excerpts, not an AI-generated explanation.')}


async def read_upload(file, pdf_allowed=True):
    try:
        data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    finally:
        await file.close()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, 'Maximum upload size is 6 MB.')
    if pdf_allowed and data.startswith(b'%PDF-'):
        return data, 'application/pdf'
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(data))
            if image.width * image.height > 16_000_000 or image.format not in ('JPEG', 'PNG', 'WEBP'):
                raise ValueError()
            image.load()
            image = image.convert('RGB')
            image.thumbnail((1800, 1800))
            output = io.BytesIO()
            image.save(output, format='JPEG', quality=85)  # strips EXIF/location metadata
            return output.getvalue(), 'image/jpeg'
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombWarning, Image.DecompressionBombError):
        raise HTTPException(415, 'Use a valid JPEG, PNG, WebP image (up to 16 megapixels) or a PDF report.') from None


def pdf_text(data):
    try:
        reader = PdfReader(io.BytesIO(data), strict=True)
        if reader.is_encrypted or len(reader.pages) > 5:
            raise ValueError()
        return '\n'.join(line for p in reader.pages for line in (p.extract_text() or '').splitlines() if len(line)<180)[:60000]
    except Exception:
        raise HTTPException(422, 'Cannot read this PDF. Use an unencrypted report of up to 5 pages, or enter the values manually.') from None


@app.post('/reports/extract')
async def extract(file: UploadFile = File(...), consent: bool = Form(False)):
    data, mime = await read_upload(file)
    if mime == 'application/pdf':
        text = await run_in_threadpool(pdf_text, data)
        return {'rows': parse_text(text), 'method': 'PDF text · local extraction',
                'notice': 'Review against the original report. Scanned or complex tables may require manual entry. No AI received this report.'}
    if not consent:
        raise HTTPException(403, 'Photo extraction needs your permission to send the photo to Groq. You can enter values manually instead.')
    result = await generate({'task': 'OCR only. Copy printed test name, value, unit and reference interval. Do not infer missing text. Return JSON: answer (short string), source_ids: [], rows: [{name,value,unit,reference}] with all fields strings. Leave unclear fields empty. No interpretation.'}, data, mime, True)
    try:
        rows = [LabRow.model_validate(r).model_dump() for r in result.get('rows', [])[:80]]
    except (ValueError, TypeError):
        raise HTTPException(503, 'Extraction was not usable. Please enter the printed values manually.') from None
    return {'rows': rows, 'method': 'AI transcription · unverified', 'notice': 'Check every field against your report before continuing. AI can misread numbers and units.'}


class Report(BaseModel):
    rows: list[LabRow] = Field(min_length=1, max_length=80)
    confirmed: bool = False
    language: Literal['en', 'hi'] = 'en'
    consent: bool = False
    book_consent: bool = False


@app.post('/reports/explain')
async def explain(body: Report):
    if not body.confirmed:
        raise HTTPException(422, 'Review and confirm the extracted values first.')
    output = []
    for row in body.rows:
        result = compare(row)
        meaning, found = education(row.name, body.language, knowledge)
        result['sources'] = found
        result['explanation'] = ('यह तुलना केवल रिपोर्ट पर दी गई सीमा से है। कम या अधिक मान किसी बीमारी को साबित नहीं करता। संदर्भ और लक्षणों के लिए डॉक्टर से बात करें।' if body.language == 'hi' else
            'This compares only with the range you confirmed. An out-of-range result does not prove a disease. A clinician can interpret it with your symptoms and history.')
        result['explanation'] = meaning + ' ' + result['explanation']
        output.append(result)
    response={'rows': output, 'notice': 'Outside the printed range does not establish a critical result. Laboratory-specific critical thresholds are not inferred.'}
    if body.consent and settings.groq_api_key:
        found=[]
        for row in sorted(output,key=lambda r:0 if r['status'] in ('high','low') else 1):
            for source in row['sources'] + knowledge.for_chat(row['name']):
                if source['id'] not in {s['id'] for s in found}:found.append(source)
        if found:
            selected=found[:5]
            if body.book_consent and private_enabled() and private_reference is not None:
                query=' '.join(r['name'] for r in sorted(output,key=lambda r:0 if r['status'] in ('high','low') else 1)[:5])
                book=private_reference.search(query,2)
                if book:selected=found[:3]+book
            try:
                result=await generate({'task':'Explain the reviewed report. Prioritize high/low values, explain test meanings, possible associations and general clinician-led next steps. Never diagnose, promise a cure, invent critical thresholds or change deterministic classifications. Missing units/ranges remain unclear. Use headings and bullets.',
                                       'reviewed_values':[{k:v for k,v in r.items() if k not in ('sources','explanation')} for r in output],
                                       'language':body.language,'detail':'detailed','sources':knowledge.context(selected,'blood report explanation','detailed')})
                cited=[s for s in selected if s['id'] in result['source_ids']]
                response['overview']={'answer':result['answer'] if cited else UNSUPPORTED[body.language],'sources':cited, 'mode':'AI report explanation' if cited else 'unsupported'}
            except HTTPException:
                response['notice'] += ' AI explanation is unavailable; reviewed range comparisons are still shown.'
    return response


@app.post('/skin')
async def skin(file: UploadFile = File(...), symptoms: str = Form('', max_length=1500),
               language: Literal['en', 'hi'] = Form('en'), consent: bool = Form(False), book_consent: bool = Form(False)):
    if not consent:
        raise HTTPException(403, 'Your permission is required before sending a photo and symptoms to Groq.')
    if urgent(symptoms):
        return {'answer': EMERGENCY[language], 'sources': [], 'mode': 'urgent guidance'}
    data, mime = await read_upload(file, False)
    found = knowledge.search('burns' if re.search('burn|जल', symptoms, re.I) else 'rashes', 2)
    if book_consent and private_enabled() and private_reference is not None:
        found+=private_reference.search(symptoms,2)
    result = await generate({'task': 'Cautiously describe visible features in this health photo. Say if the subject or image quality cannot be supported. Never interpret X-rays or internal medical imaging. No diagnosis or treatment claims from appearance. Ask duration and pain/spread. Use sources only for general education.',
                             'symptoms': symptoms, 'language': language, 'detail':'detailed',
                             'sources': knowledge.context(found,symptoms,'detailed')}, data, mime, True)
    return {'answer': result['answer'], 'sources': [s for s in found if s['id'] in result['source_ids']], 'mode': 'AI visual description · uncertain'}
