from starlette.responses import JSONResponse


class BodyLimitMiddleware:
    """Enforce bytes actually received, including a chunked multipart request."""
    def __init__(self, app, limit):
        self.app = app
        self.limit = limit

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or scope['method'] not in ('POST', 'PUT', 'PATCH'):
            return await self.app(scope, receive, send)
        count = 0
        messages = []
        while True:
            message = await receive()
            count += len(message.get('body', b''))
            if count > self.limit:
                await JSONResponse({'detail':'Upload too large. Maximum file size is 6 MB.'},413)(scope,receive,send)
                return
            messages.append(message)
            if message['type'] == 'http.disconnect' or not message.get('more_body',False):
                break
        position = 0
        async def bounded_receive():
            nonlocal position
            if position < len(messages):
                message = messages[position]
                position += 1
                return message
            return await receive()
        await self.app(scope, bounded_receive, send)
