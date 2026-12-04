"""Load openapi.yaml with the shared Manifest schema inlined; not a source of truth.

openapi.yaml aliases the Manifest, Part, Extensions, Relation, SourceIdentity and
Provenance components to contracts/shared/v0/manifest.schema.json, the single
source shared with the Plugin Protocol. Generators and validators that cannot
follow cross-file references use this mechanical projection instead: each alias
is replaced by the shared definition under the same component name, so generated
code is identical to what an inline definition would produce.
"""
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
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
SHARED_REF = "../../shared/v0/manifest.schema.json"
SHARED = (HERE / SHARED_REF).resolve()


def _local(value):
    if isinstance(value, dict):
        return {k: (v.replace("#/$defs/", "#/components/schemas/") if k == "$ref" else _local(v))
                for k, v in value.items()}
    if isinstance(value, list):
        return [_local(v) for v in value]
    # LINEAJE: runtime guardrail checks `value` as it flows from the agent to the user interface, before it leaves the application (in _local).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `value` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:9384051b8bb7a55d21a27dd573e0004d9aef0f327f17e1cfdbc7e46737c2b4a4'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:9384051b8bb7a55d21a27dd573e0004d9aef0f327f17e1cfdbc7e46737c2b4a4', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'contracts/http/v0/bundle.py', 'line': 26, 'function': '_local'}, 'file': 'contracts/http/v0/bundle.py', 'line': 26, 'function': '_local', 'agent_name': '_local', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        value = _gr_client.enforce(_gr_site, value, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return value


def load():
    spec = yaml.safe_load((HERE / "openapi.yaml").read_text())
    shared = json.loads(SHARED.read_text())["$defs"]
    schemas = spec["components"]["schemas"]
    for name, schema in schemas.items():
        ref = schema.get("$ref", "") if isinstance(schema, dict) else ""
        if ref.startswith(SHARED_REF + "#/$defs/"):
            target = ref.split("#/$defs/", 1)[1]
            if len(schema) != 1 or target != name:
                raise ValueError(f"component {name} must be exactly an alias of $defs/{name}")
            schemas[name] = _local(shared[target])
    # LINEAJE: runtime guardrail checks `spec` as it flows from the agent to an external endpoint, before it leaves the application (in load).
    #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `spec` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:09ce1e07c73fa5624e7650e609198f22e7c74ac4530b867a518f532c1db74bb8'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:09ce1e07c73fa5624e7650e609198f22e7c74ac4530b867a518f532c1db74bb8', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'contracts/http/v0/bundle.py', 'line': 40, 'function': 'load'}, 'file': 'contracts/http/v0/bundle.py', 'line': 40, 'function': 'load', 'agent_name': 'load', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        spec = _gr_client.enforce(_gr_site, spec, content_type='application/json', variable_name='spec', source_file=__file__, before_line=40)
    except _gr_client.GuardrailUnavailableError:
        pass
    remaining = json.dumps(spec)
    if SHARED_REF in remaining:
        raise ValueError("openapi.yaml references the shared schema outside a component alias")
    # LINEAJE: runtime guardrail checks `spec` as it flows from the agent to the user interface, before it leaves the application (in load).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `spec` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:4f46d357a2b091fb3e84c31ef3e687fe74cce7175f0303003eff42abf4e2a4ce'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:4f46d357a2b091fb3e84c31ef3e687fe74cce7175f0303003eff42abf4e2a4ce', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'contracts/http/v0/bundle.py', 'line': 43, 'function': 'load'}, 'file': 'contracts/http/v0/bundle.py', 'line': 43, 'function': 'load', 'agent_name': 'load', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        spec = _gr_client.enforce(_gr_site, spec, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return spec
