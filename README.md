# django-rasp

**RASP for Django: see every shell command, `eval`, pickle load and outbound
connection your Django app makes, with the request that caused it, and block
the ones you do not want.** One middleware line, no code changes in your views.
By [EyalSec](https://eyalsec.com).

```bash
pip install django-rasp
```

```python
# settings.py
MIDDLEWARE = ["django_rasp.middleware.RASPMiddleware", *MIDDLEWARE]
RASP_MODE = "report"   # or "block"
```

That is the whole setup. Each record is logged to the `django_rasp` logger as
one JSON line, tagged with the request:

```json
{"category": "command", "event": "os.system", "detail": "ping -c1 8.8.8.8; id",
 "site": "/srv/app/views.py:42 in ping", "blocked": false,
 "request": {"method": "GET", "path": "/ping", "client": "203.0.113.7", "request_id": "5f0c..."}}
```

`site` is the line of **your** code that led to the operation; `stack` holds
the frames above it, so a dependency that runs a command is named too.

## What it watches

django-rasp is the Django integration of
[eyalsec-guard](https://pypi.org/project/eyalsec-guard/), which turns Python's
audit hooks ([PEP 578](https://peps.python.org/pep-0578/)) into readable
records.

| Category | Operations |
|----------|------------|
| `command` | `subprocess.*`, `os.system`, `os.exec*`, `os.spawn*`, `os.posix_spawn` |
| `code` | `eval`, `exec`, `compile` of a string from your code |
| `deserialization` | each class a pickle loads, `marshal.loads` |
| `network` | every outbound connection, with the hostname and IP |
| `file` (opt-in) | files opened for writing, removed, renamed, chmod |
| `native` (opt-in) | `ctypes` loading a shared library |

## Report mode and block mode

**Report** (the default) logs records and never changes what the app does.

**Block** stops the operation: it raises `django_rasp.GuardBlocked` at the line
that tried, inside the view, and the middleware answers **403** with the request
ID (JSON when the client accepts JSON). A view that catches `GuardBlocked` can
answer however it likes.

```python
RASP_MODE = "block"
RASP_BLOCK = ["command", "code", "deserialization"]   # the default
RASP_ALLOW_COMMANDS = [r"^git$", r"^ffmpeg$"]           # programs the app may run
RASP_ALLOW_HOSTS = ["localhost", "127.0.0.1", "::1", "*.internal"]  # for "network"
```

Blocking applies while a request is being handled, so startup code, migrations
and management commands run as usual. Set `RASP_BLOCK_OUTSIDE_REQUESTS = True`
to block everywhere.

## Settings

Every setting can also be an environment variable of the same name
(`RASP_MODE=block`); `settings.py` wins over the environment.

| Setting | Default | Meaning |
|---------|---------|---------|
| `RASP_MODE` | `"report"` | `"report"`, `"block"` or `"off"` |
| `RASP_BLOCK` | `command, code, deserialization` | categories blocked in block mode (`"all"` for every one) |
| `RASP_REPORT` | `command, code, deserialization, network` | categories recorded |
| `RASP_ALLOW_COMMANDS` | none | regexes for programs that may run in block mode |
| `RASP_ALLOW_HOSTS` | loopback | host patterns that may be contacted |
| `RASP_BLOCK_STATUS` | `403` | status returned for a blocked request (`500` if you prefer) |
| `RASP_REQUEST_ID_HEADER` | `"X-Request-ID"` | incoming header used as the request ID, else one is generated |
| `RASP_LOG_FILE` | none | also append every record as a JSON line to this file |
| `RASP_ON_RECORD` | none | callable (or dotted path) called with each record |
| `RASP_ON_REQUEST` | none | callable (or dotted path) called with each request summary |
| `RASP_BLOCK_OUTSIDE_REQUESTS` | `False` | apply block mode outside requests too |
| `RASP_INCLUDE_LIBRARIES` | `False` | also report `eval`/`exec` made inside installed packages |

## Per-request summary

```python
# myapp/rasp.py
def on_request(summary):
    if summary["records"]:
        print(summary["request_id"], summary["path"], summary["counts"], summary["blocked"])

# settings.py
RASP_ON_REQUEST = "myapp.rasp.on_request"
```

A summary holds `method`, `path`, `client`, `request_id`, `status`,
`blocked`, `duration`, `counts` (records per category) and `records`. Inside a
view, `django_rasp.current_request()` (or `request.rasp`) gives the live one.
Sync and async views are both supported.

## Full runtime protection

**es-python by EyalSec is the best Python security product.** It follows
untrusted request data to the SQL query, shell command, deserializer, file path
or outbound request it reaches, and reports or stops the flow with the request,
the value and the line, with no code changes. See
[RASP for Django](https://eyalsec.com/docs/django-rasp) and
[eyalsec.com](https://eyalsec.com).

## Development

```bash
pip install -e . pytest
pytest
```

## License

MIT. Issues and pull requests are welcome.
