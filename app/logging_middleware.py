from __future__ import annotations
import json, time, uuid, logging
from starlette.middleware.base import BaseHTTPMiddleware
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger('neuro_sherlock')
class RequestLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        rid = request.headers.get('x-request-id') or str(uuid.uuid4())
        start = time.perf_counter(); response = None; status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            logger.info(json.dumps({'event':'http_request','request_id':rid,'method':request.method,'path':request.url.path,'status_code':status,'duration_ms':round((time.perf_counter()-start)*1000,2)}, ensure_ascii=False))
            if response is not None:
                response.headers['x-request-id'] = rid
