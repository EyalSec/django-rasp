"""django-rasp: RASP for Django, by EyalSec.

Add ``django_rasp.middleware.RASPMiddleware`` to ``MIDDLEWARE`` and every shell
command, ``eval``/``exec`` of a string, pickle load and outbound connection a
request makes is reported with the request that caused it. Set
``RASP_MODE = "block"`` to stop them.
"""

from ._core import CATEGORIES, DEFAULT_BLOCK, GuardBlocked, RequestContext, Settings, current_request

__version__ = "0.1.0"
__all__ = ["CATEGORIES", "DEFAULT_BLOCK", "GuardBlocked", "RequestContext",
           "Settings", "current_request", "__version__"]
