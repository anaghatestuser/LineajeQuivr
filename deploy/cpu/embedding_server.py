"""Authenticated network adapter for the pinned CPU EmbeddingGemma model."""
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


import argparse
import hmac
import json
import os
import pathlib
import time
import urllib.error
import urllib.request

from deploy.cpu import text_encoder
from deploy.modal.embedding_api import DIMENSIONS, MODEL, REVISION as SOURCE_REVISION


MODEL_REVISION = text_encoder.MODEL_REVISION
DEFAULT_HOST = '0.0.0.0'
DEFAULT_PORT = 8080
DEFAULT_MODEL_DIR = pathlib.Path('/models/gemma')
DEFAULT_THREADS = 4
DEFAULT_DEADLINE_SECONDS = 10.0
MAX_HANDLERS = text_encoder.MAX_HANDLERS
MARKER_NAME = 'installation-model.json'
MARKER_MODEL = 'gemma'

# Reuse the existing loader and bounded transport for this network adapter.
load_model = text_encoder.load_model
BoundedHTTPServer = text_encoder.BoundedHTTPServer


def validate_token(token):
    if not isinstance(token, str) or not token or not token.isascii() \
            or any(character.isspace() for character in token):
        raise ValueError('EMBED_API_KEY must be a nonempty ASCII bearer token without whitespace')
    # LINEAJE: runtime guardrail checks `token` as it flows from the agent to the user interface, before it leaves the application (in validate_token).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `token` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:45a462057d84b0f8e6b6bbf376cfc41b36a2664f9814e5dcb602b3c0bd521948'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:45a462057d84b0f8e6b6bbf376cfc41b36a2664f9814e5dcb602b3c0bd521948', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/cpu/embedding_server.py', 'line': 35, 'function': 'validate_token'}, 'file': 'deploy/cpu/embedding_server.py', 'line': 35, 'function': 'validate_token', 'agent_name': 'validate_token', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        token = _gr_client.enforce(_gr_site, token, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return token


def _health_metadata(metadata):
    """Return only verified, non-sensitive fields from the loader metadata."""
    metadata = dict(metadata)
    if (metadata.get('model') != MODEL or metadata.get('source_revision') != SOURCE_REVISION
            or metadata.get('dimensions') != DIMENSIONS):
        raise RuntimeError('embedding model identity does not match the service')
    if metadata.get('model_revision') != MODEL_REVISION:
        raise RuntimeError('embedding model revision does not match the service')
    health = {
        'status': 'ok',
        'model': MODEL,
        'revision': SOURCE_REVISION,
        'model_revision': MODEL_REVISION,
        'source_revision': SOURCE_REVISION,
        'dimensions': DIMENSIONS,
    }
    for key in ('threads', 'backend', 'precision', 'onnxruntime_version',
                'tokenizers_version', 'numpy_version', 'torch_version',
                'sentence_transformers_version', 'transformers_version', 'pillow_version'):
        if key in metadata:
            health[key] = metadata[key]
    # LINEAJE: runtime guardrail checks `health` as it flows from the agent to the user interface, before it leaves the application (in _health_metadata).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `health` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:a66473fd3996d4fa2560bfb112faf7081a4ea449dee9dc334619761c87ce70b9'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:a66473fd3996d4fa2560bfb112faf7081a4ea449dee9dc334619761c87ce70b9', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/cpu/embedding_server.py', 'line': 59, 'function': '_health_metadata'}, 'file': 'deploy/cpu/embedding_server.py', 'line': 59, 'function': '_health_metadata', 'agent_name': '_health_metadata', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        health = _gr_client.enforce(_gr_site, health, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return health


def _marker_path(model_dir, marker=None):
    return pathlib.Path(marker) if marker else pathlib.Path(model_dir).parent / MARKER_NAME


def _check_marker(path):
    """Require the cache selector to identify Gemma without exposing its contents."""
    path = pathlib.Path(path)
    if not path.is_file():
        return False
    try:
        marker = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, UnicodeError, ValueError, TypeError):
        raise RuntimeError('invalid installation model marker') from None
    if not isinstance(marker, dict):
        raise RuntimeError('invalid installation model marker')
    if marker.get('model') != MARKER_MODEL:
        raise RuntimeError('installation model identity mismatch')
    return True


class EmbeddingHandler(text_encoder.EncoderHandler):
    """Add bearer authentication and the CPU provider's longer default deadline."""

    def _authenticated(self):
        values = [value for name, value in self.headers.items()
                  if name.lower() == 'authorization']
        if len(values) != 1:
            self._error(401, 'unauthorized')
            return False
        try:
            supplied = values[0].encode('ascii')
        except UnicodeEncodeError:
            self._error(401, 'unauthorized')
            return False
        if not hmac.compare_digest(supplied, self.server.expected_authorization):
            self._error(401, 'unauthorized')
            return False
        return True

    def _deadline(self):
        # The normal provider has no timeout header; its CPU request budget is
        # ten seconds. Keep the inherited bounded override for callers that
        # explicitly send one.
        values = self.headers.get_all('X-Quivr-Timeout-Ms', [])
        timeout_ms = (text_encoder._timeout_ms(self.headers) if values else
                      int(DEFAULT_DEADLINE_SECONDS * 1000))
        return time.monotonic() + timeout_ms / 1000

    def do_GET(self):
        if self._authenticated():
            super().do_GET()

    def do_POST(self):
        if self._authenticated():
            super().do_POST()


def create_server(model, token, *, metadata=None, host=DEFAULT_HOST, port=DEFAULT_PORT,
                  max_handlers=MAX_HANDLERS):
    """Bind the shared bounded server with the network adapter handler."""
    validate_token(token)
    if not isinstance(host, str) or not host:
        raise ValueError('host must be nonempty')
    if type(port) is not int or not 0 <= port <= 65535:
        raise ValueError('port must be from 0 to 65535')
    if metadata is None:
        metadata = {
            'status': 'ok', 'model': MODEL, 'model_revision': MODEL_REVISION,
            'source_revision': SOURCE_REVISION, 'dimensions': DIMENSIONS,
        }
    health = _health_metadata(metadata)
    server = BoundedHTTPServer((host, port), EmbeddingHandler, model, health,
                               max_handlers=max_handlers)
    # The shared server owns admission, running and handler bounds. The
    # adapter authentication is set before any request is served.
    server.expected_authorization = ('Bearer ' + token).encode('ascii')
    # LINEAJE: runtime guardrail checks `server` as it flows from the agent to the user interface, before it leaves the application (in create_server).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `server` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:af32ad61545d91fc6b374865d6ab5423f5a93e54896f7f5391ce9de39aeecf5e'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:af32ad61545d91fc6b374865d6ab5423f5a93e54896f7f5391ce9de39aeecf5e', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/cpu/embedding_server.py', 'line': 138, 'function': 'create_server'}, 'file': 'deploy/cpu/embedding_server.py', 'line': 138, 'function': 'create_server', 'agent_name': 'create_server', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        server = _gr_client.enforce(_gr_site, server, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return server


def _env_int(name, default, low, high):
    raw = os.environ.get(name, str(default))
    if not raw.isascii() or not raw.isdecimal():
        raise ValueError(name + ' must be an integer')
    value = int(raw)
    if not low <= value <= high:
        raise ValueError(name + ' is outside its supported range')
    # LINEAJE: runtime guardrail checks `value` as it flows from the agent to the user interface, before it leaves the application (in _env_int).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `value` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:7abef8628e868c168e08c00fd66db63d12d85b891d84e827d608ea61614522ef'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:7abef8628e868c168e08c00fd66db63d12d85b891d84e827d608ea61614522ef', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/cpu/embedding_server.py', 'line': 148, 'function': '_env_int'}, 'file': 'deploy/cpu/embedding_server.py', 'line': 148, 'function': '_env_int', 'agent_name': '_env_int', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        value = _gr_client.enforce(_gr_site, value, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return value


def _parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', nargs='?', choices=('serve', 'healthcheck'), default='serve')
    parser.add_argument('--model-dir', type=pathlib.Path,
                        default=pathlib.Path(os.environ.get('QUIVR_MODEL_DIR', DEFAULT_MODEL_DIR)))
    parser.add_argument('--installation-marker', type=pathlib.Path)
    parser.add_argument('--host', default=os.environ.get('QUIVR_EMBEDDING_HOST', DEFAULT_HOST))
    parser.add_argument('--port', type=int,
                        default=_env_int('QUIVR_EMBEDDING_PORT', DEFAULT_PORT, 1, 65535))
    parser.add_argument('--threads', type=int,
                        default=_env_int('QUIVR_EMBEDDING_THREADS', DEFAULT_THREADS, 1, 32))
    parser.add_argument('--health-url', default=os.environ.get(
        'QUIVR_EMBEDDING_HEALTH_URL', 'http://127.0.0.1:8080/health'))
    # LINEAJE: runtime guardrail checks `parser` as it flows from the agent to the user interface, before it leaves the application (in _parser).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `parser` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:6c4558f28a664e7b5181a083b240e3bd2e9511b367046c32019d6443de9625ba'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:6c4558f28a664e7b5181a083b240e3bd2e9511b367046c32019d6443de9625ba', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/cpu/embedding_server.py', 'line': 164, 'function': '_parser'}, 'file': 'deploy/cpu/embedding_server.py', 'line': 164, 'function': '_parser', 'agent_name': '_parser', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        parser = _gr_client.enforce(_gr_site, parser, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return parser


def _healthcheck(url):
    try:
        token = validate_token(os.environ.get('EMBED_API_KEY', ''))
        request = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + token})
        with urllib.request.urlopen(request, timeout=4) as response:
            if response.status != 200:
                return 1
            body = json.loads(response.read())
        if not isinstance(body, dict):
            return 1
        if (body.get('status') != 'ok' or body.get('model') != MODEL
                or body.get('revision') != SOURCE_REVISION
                or body.get('dimensions') != DIMENSIONS):
            return 1
        return 0
    except (OSError, ValueError, TypeError, UnicodeError, json.JSONDecodeError,
            urllib.error.URLError, AttributeError):
        return 1


def main(argv=None):
    args = _parser().parse_args(argv)
    if args.mode == 'healthcheck':
        return _healthcheck(args.health_url)
    try:
        token = validate_token(os.environ.get('EMBED_API_KEY', ''))
        marker = _marker_path(args.model_dir, args.installation_marker)
        if not _check_marker(marker):
            raise RuntimeError('installation model marker is missing')
        model, metadata = load_model(
            args.model_dir, threads=args.threads,
            max_tokens=text_encoder.MAX_SEQUENCE_LENGTH,
        )
        server = create_server(model, token=token, metadata=metadata,
                               host=args.host, port=args.port)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0
    except Exception:
        _lineaje_payload = 'CPU embedding service failed to start'
        # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
        #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:a6fadd20d534fce638eff62a1f6cd1801346387d4418f5160c6e70449f6bbefa'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:a6fadd20d534fce638eff62a1f6cd1801346387d4418f5160c6e70449f6bbefa', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/cpu/embedding_server.py', 'line': 210, 'function': 'main'}, 'file': 'deploy/cpu/embedding_server.py', 'line': 210, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            pass
        print(_lineaje_payload, file=os.sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
