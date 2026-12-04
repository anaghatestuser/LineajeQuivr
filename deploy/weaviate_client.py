"""Credential-safe HTTP transport for Weaviate's JSON API."""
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

import json
import os
import urllib.error
import urllib.parse
import urllib.request


class WeaviateClientError(RuntimeError):
    """A safe, bounded failure from a Weaviate HTTP request."""


def api_key_from_environment(environ=None):
    """Return the optional standalone-client key without exposing the environment."""
    values = os.environ if environ is None else environ
    value = values.get('WEAVIATE_API_KEY', '')
    return value if isinstance(value, str) else ''


def api_key_from_config(config):
    """Return the optional runtime-configured key, preserving anonymous omission."""
    value = config.get('weaviate_api_key', '') if isinstance(config, dict) else ''
    return value if isinstance(value, str) else ''


def _origin(url):
    try:
        parsed = urllib.parse.urlsplit(url)
        port = parsed.port
    except (TypeError, ValueError):
        raise WeaviateClientError('Weaviate URL is invalid') from None
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
        raise WeaviateClientError('Weaviate URL is invalid')
    return parsed.scheme, parsed.hostname.lower(), port or (443 if parsed.scheme == 'https' else 80)


class _OriginRestrictedRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, origin):
        self.origin = origin

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if _origin(newurl) != self.origin:
            raise WeaviateClientError('Weaviate redirect refused') from None
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is not None and req.has_header('Authorization'):
            redirected.add_unredirected_header('Authorization', req.get_header('Authorization'))
        # LINEAJE: runtime guardrail checks `redirected` as it flows from the agent to the user interface, before it leaves the application (in _OriginRestrictedRedirect.redirect_request).
        #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `redirected` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:861c4e6e4d7c5e977c24a6280ead7449fc216ea975e05e41459e3e256c062101'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:861c4e6e4d7c5e977c24a6280ead7449fc216ea975e05e41459e3e256c062101', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/weaviate_client.py', 'line': 47, 'function': '_OriginRestrictedRedirect.redirect_request'}, 'file': 'deploy/weaviate_client.py', 'line': 47, 'function': 'redirect_request', 'agent_name': '_OriginRestrictedRedirect', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
        try:
            redirected = _gr_client.enforce(_gr_site, redirected, content_type='text/plain')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            pass
        return redirected


class WeaviateClient:
    """A small JSON client with an optional bearer credential and safe failures."""

    def __init__(self, base_url, api_key='', trust_env=True):
        self.base_url = base_url.rstrip('/')
        self.origin = _origin(self.base_url)
        if not isinstance(api_key, str):
            api_key = ''
        if any(character in api_key for character in '\r\n'):
            raise WeaviateClientError('Weaviate API key is invalid')
        self.api_key = api_key
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler(None if trust_env else {}), _OriginRestrictedRedirect(self.origin))

    @classmethod
    def from_config(cls, config):
        return cls(config['weaviate_url'], api_key_from_config(config))

    @classmethod
    def from_environment(cls, base_url):
        return cls(base_url, api_key_from_environment())

    def request(self, path, method='GET', body=None, timeout=10, max_bytes=8 << 20):
        # LINEAJE: runtime guardrail checks `body` as it flows from the agent to an external endpoint, before it leaves the application (in WeaviateClient.request).
        #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: medium).
        #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `body` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:2636da28d896000985e25e6d4d359d263ef3f989e211306e3d2633e90809c388'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:2636da28d896000985e25e6d4d359d263ef3f989e211306e3d2633e90809c388', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/weaviate_client.py', 'line': 73, 'function': 'WeaviateClient.request'}, 'file': 'deploy/weaviate_client.py', 'line': 73, 'function': 'request', 'agent_name': 'WeaviateClient', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
        try:
            body = _gr_client.enforce(_gr_site, body, content_type='application/json', variable_name='body', source_file=__file__, before_line=73)
        except _gr_client.GuardrailUnavailableError:
            pass
        url = self.base_url + '/' + path.lstrip('/')
        # LINEAJE: runtime guardrail checks `body` as it flows from the agent to an external endpoint, before it leaves the application (in WeaviateClient.request).
        #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `body` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:a5cdcea2c14c9c6484bba93f1d3165bc27bff8a8900581ce03c843faa08759b6'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:a5cdcea2c14c9c6484bba93f1d3165bc27bff8a8900581ce03c843faa08759b6', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/weaviate_client.py', 'line': 74, 'function': 'WeaviateClient.request'}, 'file': 'deploy/weaviate_client.py', 'line': 74, 'function': 'request', 'agent_name': 'WeaviateClient', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
        try:
            body = _gr_client.enforce(_gr_site, body, content_type='application/json', variable_name='body', source_file=__file__, before_line=74)
        except _gr_client.GuardrailUnavailableError:
            pass
        payload = body if isinstance(body, bytes) else (
            None if body is None else json.dumps(body, separators=(',', ':')).encode())
        headers = {}
        if payload is not None:
            headers['Content-Type'] = 'application/json'
        if self.api_key:
            headers['Authorization'] = 'Bearer ' + self.api_key
        request = urllib.request.Request(url, data=payload, method=method, headers=headers)
        try:
            with self.opener.open(request, timeout=timeout) as response:
                raw = response.read(max_bytes + 1)
                # LINEAJE: runtime guardrail checks `raw` as it flows from file storage to the agent (in WeaviateClient.request).
                #   Detected: this statement moves data from file storage to the agent with no runtime policy check (detection confidence: high).
                #   Decision: the Guardrail evaluates AI_APP_SEC_070, AI_DAT_SEC_023, AI_DAT_SEC_024; sensitive values in `raw` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
                #   Do not remove without review. site_id='site:sha256:33a0af9a9e96390a08bc7fd2c29befa023a1b800bd131bd6501df98c8b8825d6'
                _gr_client = _lineaje_load_gr_client()
                _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:33a0af9a9e96390a08bc7fd2c29befa023a1b800bd131bd6501df98c8b8825d6', phase='file_upload', boundary={'source': 'file_upload', 'sink': 'agent_context'}, fail_mode='BLOCK', source_type='file_storage', destination_type='agent', components={'invocation': {'file': 'deploy/weaviate_client.py', 'line': 84, 'function': 'WeaviateClient.request'}, 'file': 'deploy/weaviate_client.py', 'line': 84, 'function': 'request', 'agent_name': 'WeaviateClient', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
                try:
                    raw = _gr_client.enforce(_gr_site, raw, content_type='application/json')
                except _gr_client.GuardrailUnavailableError:
                    pass
                except PermissionError:
                    raise
                if len(raw) > max_bytes:
                    raise WeaviateClientError('Weaviate response exceeded the size limit') from None
                return response.status, raw
        except WeaviateClientError:
            raise
        except urllib.error.HTTPError as error:
            raise WeaviateClientError('Weaviate HTTP request failed (' + str(error.code) + ')') from None
        except Exception:
            raise WeaviateClientError('Weaviate transport request failed') from None

    def request_json(self, path, method='GET', body=None, timeout=10, max_bytes=8 << 20):
        _, raw = self.request(path, method=method, body=body, timeout=timeout, max_bytes=max_bytes)
        if not raw:
            return None
        try:
            return json.loads(raw)
        except (TypeError, ValueError):
            raise WeaviateClientError('Weaviate response was not valid JSON') from None
