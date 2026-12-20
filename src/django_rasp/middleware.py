"""Django middleware: request-scoped reporting and blocking with eyalsec-guard."""

from __future__ import annotations

from asgiref.sync import iscoroutinefunction, markcoroutinefunction
from django.conf import settings as django_settings
from django.http import HttpResponse, JsonResponse

from ._core import GuardBlocked, RASPEngine, Settings


def _config() -> dict:
    return {k: getattr(django_settings, k) for k in dir(django_settings) if k.startswith("RASP_")}


class RASPMiddleware:
    """Runtime application self-protection for Django.

    Settings (each may also be an environment variable of the same name):
    ``RASP_MODE`` ("report", "block" or "off"), ``RASP_BLOCK``,
    ``RASP_REPORT``, ``RASP_ALLOW_COMMANDS``, ``RASP_ALLOW_HOSTS``,
    ``RASP_BLOCK_STATUS``, ``RASP_REQUEST_ID_HEADER``, ``RASP_LOG_FILE``,
    ``RASP_ON_REQUEST``, ``RASP_ON_RECORD``, ``RASP_BLOCK_OUTSIDE_REQUESTS``,
    ``RASP_INCLUDE_LIBRARIES``.
    """

    sync_capable = True
    async_capable = True

    def __init__(self, get_response):
        self.get_response = get_response
        self.engine = RASPEngine(Settings.resolve(config=_config()))
        self.engine.install()
        self._async = iscoroutinefunction(get_response)
        if self._async:
            markcoroutinefunction(self)

    def _begin(self, request):
        header = self.engine.settings.request_id_header
        rid = request.headers.get(header) if header else None
        ctx, token = self.engine.begin(request.method, request.path,
                                       request.META.get("REMOTE_ADDR"), rid)
        request.rasp = ctx
        return ctx, token

    def __call__(self, request):
        if self._async:
            return self.__acall__(request)
        if self.engine.settings.mode == "off":
            return self.get_response(request)
        ctx, token = self._begin(request)
        status = None
        try:
            response = self.get_response(request)
            status = response.status_code
            return response
        finally:
            self.engine.end(ctx, token, status)

    async def __acall__(self, request):
        if self.engine.settings.mode == "off":
            return await self.get_response(request)
        ctx, token = self._begin(request)
        status = None
        try:
            response = await self.get_response(request)
            status = response.status_code
            return response
        finally:
            self.engine.end(ctx, token, status)

    def process_exception(self, request, exception):
        if not isinstance(exception, GuardBlocked):
            return None
        ctx = getattr(request, "rasp", None)
        rid = ctx.request_id if ctx is not None else ""
        status = self.engine.settings.block_status
        body = {"detail": "Blocked by runtime protection.", "request_id": rid}
        if "json" in request.headers.get("Accept", ""):
            return JsonResponse(body, status=status)
        return HttpResponse(f"{body['detail']} Request ID: {rid}\n", status=status,
                            content_type="text/plain; charset=utf-8")
