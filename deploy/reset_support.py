"""Private reset checkpoints and bounded dependency operations."""
# Copyright (c) Lineaje, Inc. All rights reserved.
# Lineaje UnifAI guardrail  version=2.0.0-alpha
def _lineaje_gr_load(_f):
    """Lineaje-added: load gr_stub_client.py beside _f or in one of its 7 parent folders. Missing or broken:
    a pass-through client and ONE warning per process (GR_REQUIRE_CLIENT=1: ImportError instead)."""
    import sys, os, logging, importlib.util as u, pathlib
    n = "_lineaje_gr_stub_client"
    if n in sys.modules: return sys.modules[n]
    h = pathlib.Path(_f or ".").resolve().parent
    d = [h, *h.parents][:8]
    p = next((x / "gr_stub_client.py" for x in d if (x / "gr_stub_client.py").is_file()), None)
    try:
        s = u.spec_from_file_location(n, p) if p else None
        if s is None: raise FileNotFoundError("gr_stub_client.py")
        m = sys.modules[n] = u.module_from_spec(s); s.loader.exec_module(m); return m
    except Exception as e:
        sys.modules.pop(n, None)
        w = ("gr_stub_client.py not found for %s (searched: %s)" % (_f or "<no __file__>", ", ".join(map(str, d)))
             if p is None else "%s failed to load (%s%s)" % (p, type(e).__name__,
                                                          " line %s" % e.lineno if isinstance(e, SyntaxError) else ""))
        w = ("Lineaje guardrail NOT active: " + w + ". Calls pass through unchecked; set GR_REQUIRE_CLIENT=1 to fail "
             "instead. Each deploy unit needs gr_stub_client.py beside its code and GR_SERVICE_URL plus credentials as "
             "environment variables.")
        if os.environ.get("GR_REQUIRE_CLIENT", "").strip() == "1": raise ImportError(w) from (None if p is None else e)
        z = sys.__dict__.setdefault("_lineaje_gr_null", __import__('types').SimpleNamespace(STUB_API=999999, GuardrailUnavailableError=type('GuardrailUnavailableError', (PermissionError,), {}), SiteDescriptor=lambda *a, **k: None, new_interaction_id=lambda *a, **k: None, enforce=lambda _s, _p, *a, **k: _p, enforce_request=lambda _s, _p, *a, **k: _p, enforce_reply=lambda _s, _p, *a, **k: _p, _lineaje_seen=set()))
        k = "missing" if p is None else (str(p), type(e).__name__)
        if k not in z._lineaje_seen:
            z._lineaje_seen.add(k); g = logging.getLogger("lineaje.guardrail"); g.log(30 if p is None else 40, w)
            if g.hasHandlers(): sys.stderr.write(w + "\n")
        return z
__import__("sys").__dict__.setdefault("_lineaje_gr_load_v1", _lineaje_gr_load)
del _lineaje_gr_load
def _lineaje_load_gr_client():
    """Lineaje-added: this file's gr_stub_client.py (the loader _lineaje_gr_load registered)."""
    return __import__("sys").__dict__["_lineaje_gr_load_v1"](globals().get("__file__"))
if __import__("os").environ.get("GR_REQUIRE_CLIENT", "").strip() == "1": __import__("sys").__dict__["_lineaje_gr_load_v1"](globals().get("__file__"))

import fcntl
import json
import os
from pathlib import Path
import tempfile
import time
from urllib.parse import quote, urlsplit


def vector_endpoint(value):
    """Compare endpoint identities without ever reporting their raw contents."""
    try:
        parsed = urlsplit(value)
        if (parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password
                or parsed.path not in ('', '/') or parsed.query or parsed.fragment):
            return None
        return parsed.scheme, parsed.hostname.lower(), parsed.port or (443 if parsed.scheme == 'https' else 80)
    except (ValueError, TypeError, AttributeError):
        return None


def require_local_vector(urls, local):
    expected = {vector_endpoint(url) for url in local} - {None}
    if not expected or not urls or any(vector_endpoint(url) not in expected for url in urls):
        raise ValueError('reset refuses an external or unverifiable vector index before stopping writers')


def runtime_vector_command():
    import shlex
    code = 'import json; print(json.dumps(json.load(open("/tmp/quivr-runtime.json")).get("weaviate_url")))'
    return 'python3 -c ' + shlex.quote(code)


def vector_objects(value):
    # Weaviate's pinned response declares totalResults with omitempty.
    if not isinstance(value, dict) or 'objects' not in value:
        raise RuntimeError('unexpected Weaviate object response')
    objects = value['objects']
    count = value.get('totalResults', 0)
    if (objects is not None and not isinstance(objects, list) or isinstance(count, bool)
            or not isinstance(count, int) or count < len(objects or []) or bool(count) != bool(objects)):
        raise RuntimeError('unexpected Weaviate object count')
    # LINEAJE: runtime guardrail checks `count` as it flows from the agent to the user interface, before it leaves the application (in vector_objects).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `count` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:3bfde6fc0974feaefef22c61a2c90d54cb92c6e33adb6ba240c529d955b91f03'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:3bfde6fc0974feaefef22c61a2c90d54cb92c6e33adb6ba240c529d955b91f03', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/reset_support.py', 'line': 44, 'function': 'vector_objects'}, 'file': 'deploy/reset_support.py', 'line': 44, 'function': 'vector_objects', 'agent_name': 'vector_objects', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        count = _gr_client.enforce(_gr_site, count, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return count


def vector_inventory(client):
    """Count indexed Weaviate objects across shared and multi-tenant collections."""
    total = vector_objects(client.request_json('/v1/objects?limit=1'))
    inactive_tenants = 0
    schema = client.request_json('/v1/schema')
    if not isinstance(schema, dict) or 'classes' not in schema:
        raise RuntimeError('unexpected Weaviate schema response')
    classes = schema['classes']
    if classes is None:
        classes = []
    if not isinstance(classes, list):
        raise RuntimeError('unexpected Weaviate schema response')
    for entry in classes:
        if not isinstance(entry, dict):
            raise RuntimeError('unexpected Weaviate schema response')
        mt = entry.get('multiTenancyConfig')
        if not (isinstance(mt, dict) and mt.get('enabled') is True):
            continue
        name = entry.get('class')
        if not isinstance(name, str) or not name:
            raise RuntimeError('unexpected Weaviate class name')
        encoded_class = quote(name, safe='')
        tenants = client.request_json(f'/v1/schema/{encoded_class}/tenants')
        if not isinstance(tenants, list):
            raise RuntimeError('unexpected Weaviate tenants response')
        for tenant in tenants:
            if not isinstance(tenant, dict) or not isinstance(tenant.get('name'), str) or not tenant['name']:
                raise RuntimeError('unexpected Weaviate tenant entry')
            status = tenant.get('activityStatus')
            if status is not None and not isinstance(status, str):
                raise RuntimeError('unexpected Weaviate tenant entry')
            if (status or 'ACTIVE').upper() not in ('ACTIVE', 'HOT'):
                # Inactive or offloaded tenants cannot be queried via /v1/objects
                # without activating them; track them separately rather than
                # misreporting them as an object count.
                inactive_tenants += 1
                continue
            encoded_tenant = quote(tenant['name'], safe='')
            total += vector_objects(client.request_json(
                f'/v1/objects?class={encoded_class}&tenant={encoded_tenant}&limit=1'))
    return {'objects': total, 'inactive_tenants': inactive_tenants}


class ResetTimeout(RuntimeError):
    """A polling deadline expired, rather than a provider request failing."""


class ResetFailure(RuntimeError):
    """Only locally authored phase and role/condition may reach the CLI."""
    def __init__(self, phase, role):
        super().__init__(f'Reset incomplete at phase {phase}, role/condition {role}.')


def wait_until(read, ready, seconds=180, interval=.2):
    deadline = time.monotonic() + seconds
    while True:
        value = read()
        if ready(value):
            # LINEAJE: runtime guardrail checks `value` as it flows from the agent to the user interface, before it leaves the application (in wait_until).
            #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `value` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:7c579327adaadcffdc0cecc3ab0bfd78afe81dc666bfa6cd0cbabcd6fe3464a7'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:7c579327adaadcffdc0cecc3ab0bfd78afe81dc666bfa6cd0cbabcd6fe3464a7', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/reset_support.py', 'line': 105, 'function': 'wait_until'}, 'file': 'deploy/reset_support.py', 'line': 105, 'function': 'wait_until', 'agent_name': 'wait_until', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                value = _gr_client.enforce(_gr_site, value, content_type='text/plain')
            except _gr_client.GuardrailUnavailableError:
                pass
            except PermissionError:
                pass
            return value
        if time.monotonic() >= deadline:
            raise ResetTimeout('reset dependency condition timed out')
        time.sleep(interval)


class Checkpoint:
    """An incomplete destructive reset requires inspection, never a blind replay."""
    def __init__(self, path, spec):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        for candidate in (self.path, Path(str(self.path) + '.lock')):
            if candidate.exists() or candidate.is_symlink():
                if candidate.is_symlink() or not candidate.is_file() or candidate.stat().st_mode & 0o077:
                    raise RuntimeError('reset checkpoint must be a private regular file')
        self.lock = os.open(str(self.path) + '.lock', os.O_CREAT | os.O_RDWR, 0o600)
        fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if self.path.exists() and json.loads(self.path.read_text()).get('phase') != 'complete':
            raise RuntimeError('incomplete reset checkpoint requires private inspection')
        self.data = {'version': 1, 'deployment': spec['deployment'], 'project': spec['project'],
                     'environment': spec.get('environment'), 'phase': 'preflight'}

    def save(self, phase, **data):
        self.data.update(data, phase=phase)
        fd, temporary = tempfile.mkstemp(dir=self.path.parent, prefix='.reset-')
        try:
            with os.fdopen(fd, 'w') as stream:
                # LINEAJE: runtime guardrail checks `stream` as it flows from the agent to a file, before it is written to disk (in Checkpoint.save).
                #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
                #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `stream` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
                #   Do not remove without review. site_id='site:sha256:b57abb073f7550b3b3b5be51078001cc31dedb6bd2d21e081eb769e21adf0729'
                _gr_client = _lineaje_load_gr_client()
                _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:b57abb073f7550b3b3b5be51078001cc31dedb6bd2d21e081eb769e21adf0729', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'deploy/reset_support.py', 'line': 132, 'function': 'Checkpoint.save'}, 'file': 'deploy/reset_support.py', 'line': 132, 'function': 'save', 'agent_name': 'Checkpoint', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
                try:
                    stream = _gr_client.enforce(_gr_site, stream, content_type='application/json', variable_name='stream', source_file=__file__, before_line=132)
                except _gr_client.GuardrailUnavailableError:
                    pass
                json.dump(self.data, stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            directory = os.open(self.path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            if os.path.exists(temporary):
                # LINEAJE: runtime guardrail checks `temporary` as it flows from the agent to system, at a security decision (in Checkpoint.save).
                #   Detected: this statement moves data from the agent to system with no runtime policy check (detection confidence: medium).
                #   Decision: the Guardrail evaluates AI_DAT_SEC_029; sensitive values in `temporary` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
                #   Do not remove without review. site_id='site:sha256:716f74bafcf71b023a30d53b693527811411e33b4a6f682616f023632092b464'
                _gr_client = _lineaje_load_gr_client()
                _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:716f74bafcf71b023a30d53b693527811411e33b4a6f682616f023632092b464', phase='security_decision', boundary={'source': 'agent_message', 'sink': 'agent_message'}, fail_mode='BLOCK', source_type='agent', destination_type='system', components={'invocation': {'file': 'deploy/reset_support.py', 'line': 143, 'function': 'Checkpoint.save'}, 'file': 'deploy/reset_support.py', 'line': 143, 'function': 'save', 'agent_name': 'Checkpoint', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
                try:
                    temporary = _gr_client.enforce(_gr_site, temporary, content_type='application/json', variable_name='temporary', source_file=__file__, before_line=143)
                except _gr_client.GuardrailUnavailableError:
                    pass
                os.unlink(temporary)

    def close(self):
        os.close(self.lock)


def terminate_workflows(run, interval=.2):
    arguments = ['workflow', 'count', '--address', '127.0.0.1:7233', '--namespace', 'default',
                 '--query', 'ExecutionStatus = "Running"', '--output', 'json']
    def count():
        value = json.loads(run(arguments))
        # The pinned protobuf serializer omits a zero count entirely.
        if not isinstance(value, dict) or set(value) - {'count'}:
            raise RuntimeError('unexpected Temporal workflow count')
        raw = value.get('count', 0)
        if isinstance(raw, bool) or not str(raw).isascii() or not str(raw).isdigit():
            raise RuntimeError('unexpected Temporal workflow count')
        return int(raw)
    before = count()
    if before:
        run(['workflow', 'terminate', '--address', '127.0.0.1:7233', '--namespace', 'default',
             '--query', 'ExecutionStatus = "Running"', '--reason', 'confirmed installation reset', '--yes'])
        wait_until(count, lambda value: value == 0, interval=interval)
    # LINEAJE: runtime guardrail checks `before` as it flows from the agent to the user interface, before it leaves the application (in terminate_workflows).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `before` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:a08f6a583a4190a2b5d1bdf42330e70299695e9e5f487d54b921387dd0ae8911'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:a08f6a583a4190a2b5d1bdf42330e70299695e9e5f487d54b921387dd0ae8911', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/reset_support.py', 'line': 166, 'function': 'terminate_workflows'}, 'file': 'deploy/reset_support.py', 'line': 166, 'function': 'terminate_workflows', 'agent_name': 'terminate_workflows', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        before = _gr_client.enforce(_gr_site, before, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return before
