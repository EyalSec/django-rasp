"""A deliberately unsafe Django app: each view hands request data to a risky operation."""

import base64
import os
import pickle
import subprocess
import sys

from django.http import HttpResponse, JsonResponse
from django.urls import path

from django_rasp import GuardBlocked, current_request


def ping(request):
    host = request.GET.get("host", "127.0.0.1")
    rc = os.system("true " + host)
    return HttpResponse(f"rc={rc}")


def run(request):
    arg = request.GET.get("arg", "x")
    out = subprocess.run([sys.executable, "-c", "print(1)", arg], capture_output=True)
    return HttpResponse(out.stdout)


def calc(request):
    return HttpResponse(str(eval(request.GET.get("expr", "1+1"))))


def load(request):
    obj = pickle.loads(base64.b64decode(request.GET["data"]))
    return HttpResponse(repr(obj))


def caught(request):
    try:
        os.system("true")
    except GuardBlocked:
        return HttpResponse("handled")
    return HttpResponse("ran")


def whoami(request):
    ctx = current_request()
    return JsonResponse({"request_id": ctx.request_id if ctx else None})


async def async_calc(request):
    return HttpResponse(str(eval(request.GET.get("expr", "1+1"))))


urlpatterns = [
    path("ping", ping), path("run", run), path("calc", calc), path("load", load),
    path("caught", caught), path("whoami", whoami), path("acalc", async_calc),
]
