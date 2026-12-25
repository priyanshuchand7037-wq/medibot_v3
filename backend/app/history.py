"""Owner-scoped text-only history. Uploads and source passages are never persisted."""
from uuid import UUID, uuid4
from fastapi import APIRouter, Request, HTTPException, Query
from pymongo.errors import PyMongoError
from pymongo import ReturnDocument
from . import auth
from .config import settings

router = APIRouter(prefix='/history', tags=['Private history'])


def valid_id(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError):
        raise HTTPException(422, 'Invalid conversation identifier.') from None


async def owned(request, conversation_id, user):
    row = await auth.database(request).conversations.find_one({'_id': valid_id(conversation_id), 'uid': user['_id']})
    if not row:
        raise HTTPException(404, 'Conversation not found.')
    return row


def source_reference(source):
    # Keep references, not the public/private textbook text, in patient history.
    fields = ['id', 'title', 'url', 'created', 'fetched_at', 'dataset_date', 'source_type',
              'reference_title', 'published_year', 'pdf_page', 'printed_page', 'entry_title', 'section', 'publisher']
    result = {k: source[k] for k in fields if k in source}
    result['summary'] = ''
    return result


async def append_turn(request, user, conversation_id, question, answer, language):
    db = auth.database(request)
    user = await db.users.find_one({'_id': user['_id'], 'deleting': {'$ne': True}})
    if not user:
        return None, 'Your account is unavailable. This answer was not saved.'
    if not user.get('history_enabled'):
        return None, 'History saving is off. This answer remains in this tab only.'
    stamp = auth.now()
    turn = {'question': question, 'answer': answer['answer'], 'language': language,
            'mode': answer['mode'], 'sources': [source_reference(s) for s in answer.get('sources', [])],
            'created_at': stamp.isoformat()}
    if len(turn['answer']) > 30000:
        return None, 'This answer is too long to save. It is still displayed here.'
    if conversation_id:
        result = await db.conversations.update_one({'_id': valid_id(conversation_id), 'uid': user['_id'],
            '$expr': {'$lt': [{'$size': '$turns'}, settings.history_max_turns]}},
            {'$push': {'turns': turn}, '$set': {'updated_at': stamp}})
        if result.modified_count != 1:
            return None, 'This chat could not be saved. It may be full or deleted; start a new conversation.'
        return conversation_id, None
    reserved = await db.users.find_one_and_update({'_id': user['_id'], 'history_enabled': True,
        'deleting': {'$ne': True}, '$or': [{'conversation_count': {'$lt': settings.history_max_conversations}},
                                         {'conversation_count': {'$exists': False}}]},
        {'$inc': {'conversation_count': 1}}, return_document=ReturnDocument.AFTER)
    if not reserved:
        return None, 'Your saved-chat limit is reached. Delete an older chat before saving another.'
    conversation_id = str(uuid4())
    try:
        await db.conversations.insert_one({'_id': conversation_id, 'uid': user['_id'],
            'title': ' '.join(question.split())[:80], 'created_at': stamp, 'updated_at': stamp, 'turns': [turn]})
    except PyMongoError:
        await db.users.update_one({'_id':user['_id'],'conversation_count':{'$gt':0}}, {'$inc':{'conversation_count':-1}})
        raise
    return conversation_id, None


@router.get('')
async def listing(request: Request, limit: int = Query(30, ge=1, le=50), offset: int = Query(0, ge=0, le=10000)):
    identity = await auth.session(request)
    rows = await auth.database(request).conversations.find({'uid': identity['user']['_id']},
        {'turns': 0, 'uid': 0}).sort('updated_at', -1).skip(offset).limit(limit).to_list(limit)
    return {'conversations': [{'id': r['_id'], 'title': r['title'], 'updated_at': r['updated_at']} for r in rows]}


@router.get('/{conversation_id}')
async def get_conversation(conversation_id: str, request: Request):
    identity = await auth.session(request)
    row = await owned(request, conversation_id, identity['user'])
    messages = []
    for turn in row['turns']:
        messages.extend([
            {'role': 'user', 'content': turn['question'], 'language': turn['language']},
            {'role': 'assistant', 'content': turn['answer'], 'language': turn['language'],
             'result': {'answer': turn['answer'], 'mode': turn['mode'], 'sources': turn['sources']}}
        ])
    return {'id': row['_id'], 'title': row['title'], 'messages': messages}


@router.post('/{conversation_id}/delete')
async def delete_conversation(conversation_id: str, request: Request):
    identity = await auth.session(request)
    auth.csrf(request, identity)
    row = await owned(request, conversation_id, identity['user'])
    db=auth.database(request)
    deleted=await db.conversations.delete_one({'_id': row['_id'], 'uid': identity['user']['_id']})
    if deleted.deleted_count:
        await db.users.update_one({'_id':identity['user']['_id'],'conversation_count':{'$gt':0}}, {'$inc':{'conversation_count':-1}})
    return {'message': 'Conversation deleted.'}


@router.post('/delete-all')
async def delete_all(request: Request):
    identity = await auth.session(request)
    auth.csrf(request, identity)
    db=auth.database(request)
    uid=identity['user']['_id']
    snapshot=await db.conversations.find({'uid':uid},{'_id':1}).to_list(1000)
    deleted=await db.conversations.delete_many({'uid':uid,'_id':{'$in':[r['_id'] for r in snapshot]}})
    if deleted.deleted_count:
        await db.users.update_one({'_id':uid,'conversation_count':{'$gte':deleted.deleted_count}}, {'$inc':{'conversation_count':-deleted.deleted_count}})
    return {'message': 'All saved conversations deleted.'}
