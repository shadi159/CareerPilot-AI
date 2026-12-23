import asyncio
from app.core.http_security import HttpSecurity

def test_streamed_body_limit():
    messages=[]
    chunks=iter([{"type":"http.request","body":b"x"*20000,"more_body":True},
                 {"type":"http.request","body":b"x"*20000,"more_body":False}])
    async def receive():return next(chunks)
    async def send(message):messages.append(message)
    async def downstream(scope,receive,send):
        while (await receive())["type"]=="http.request":
            pass
        await send({"type":"http.response.start","status":400,"headers":[]})
        await send({"type":"http.response.body","body":b"bad"})
    asyncio.run(HttpSecurity(downstream)({"type":"http","path":"/api/v1/auth/login","headers":[]},receive,send))
    assert messages[0]["status"]==413
    assert b"Request body too large" in messages[1]["body"]
