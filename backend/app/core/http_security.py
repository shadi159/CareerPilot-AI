"""Bound request body before parsing and add response headers."""
from starlette.responses import JSONResponse
from starlette.datastructures import MutableHeaders

class HttpSecurity:
    def __init__(self,app):
        self.app=app

    async def __call__(self,scope,receive,send):
        if scope["type"]!="http":
            return await self.app(scope,receive,send)
        path=scope.get("path","")
        is_api=path.startswith("/api/")
        # Resumes support 10 MiB files + multipart envelope; all other API bodies
        # are bounded to 2 MiB for editable profile JSON.
        limit=11*1024*1024 if path=="/api/v1/resumes" else 2*1024*1024
        if path.startswith("/api/v1/auth/"):
            limit=32*1024
        total=0
        too_large=False
        started=False

        async def secured_send(message):
            nonlocal started
            if message["type"]=="http.response.start":
                started=True
                headers=MutableHeaders(scope=message)
                headers["X-Content-Type-Options"]="nosniff"
                headers["X-Frame-Options"]="DENY"
                headers["Referrer-Policy"]="no-referrer"
                if is_api:
                    headers["Cache-Control"]="no-store"
            await send(message)

        # Preflight Content-Length is fast; count streamed chunks as well.
        if is_api:
            for key,value in scope.get("headers",[]):
                if key==b"content-length":
                    try:
                        declared=int(value)
                    except ValueError:
                        return await JSONResponse({"detail":"Invalid content length"},400)(scope,receive,secured_send)
                    if declared<0 or declared>limit:
                        return await JSONResponse({"detail":"Request body too large"},413)(scope,receive,secured_send)
        async def limited_receive():
            nonlocal total,too_large
            message=await receive()
            if is_api and message["type"]=="http.request":
                total+=len(message.get("body",b""))
                if total>limit:
                    too_large=True
                    # Disconnect downstream body parser without retaining further data.
                    return {"type":"http.disconnect"}
            return message
        async def capped_send(message):
            if too_large and message["type"]=="http.response.start":
                return await JSONResponse({"detail":"Request body too large"},413)(scope,receive,secured_send)
            if too_large:
                return
            await secured_send(message)
        try:
            await self.app(scope,limited_receive,capped_send)
        except Exception:
            if too_large and not started:
                return await JSONResponse({"detail":"Request body too large"},413)(scope,receive,secured_send)
            raise
