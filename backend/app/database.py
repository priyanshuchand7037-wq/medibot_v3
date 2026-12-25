"""Persistent Atlas connection. No silent in-memory fallback for real accounts."""
from pymongo import AsyncMongoClient, ASCENDING
from pymongo.errors import PyMongoError
from .config import settings


async def connect(app):
    app.state.database = None
    app.state.database_client = None
    if not settings.mongodb_uri:
        return
    client = AsyncMongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=6000,
                              connectTimeoutMS=6000, maxPoolSize=10, tz_aware=True)
    try:
        await client.admin.command('ping')
        db = client[settings.mongodb_db]
        await db.users.create_index('email', unique=True)
        await db.sessions.create_index('expires_at', expireAfterSeconds=0)
        await db.sessions.create_index('uid')
        await db.conversations.create_index([('uid', ASCENDING), ('updated_at', ASCENDING)])
        await db.auth_limits.create_index('expires_at', expireAfterSeconds=0)
        app.state.database, app.state.database_client = db, client
    except PyMongoError:
        await client.close()
        # Never log connection strings, account identifiers or provider errors.


async def close(app):
    client = getattr(app.state, 'database_client', None)
    if client is not None:
        await client.close()
