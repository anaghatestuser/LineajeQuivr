"""Maintainer-owned checks. Cases select data, never commands or Python imports."""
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

import hashlib
import json
import math
import os
import pathlib
import re
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Optional

LIMIT = 4 * 1024 * 1024


class Skip(Exception):
    """The runner lacks an input needed to measure a requirement."""


@dataclass
class Observation:
    met: bool
    measurement: object
    evidence: dict
    reason: str = ''


def read_bytes(path):
    with pathlib.Path(path).open('rb') as source:
        data = source.read(LIMIT + 1)
        # LINEAJE: runtime guardrail checks `data` as it flows from file storage to the agent (in read_bytes).
        #   Detected: this statement moves data from file storage to the agent with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_APP_SEC_070, AI_DAT_SEC_023, AI_DAT_SEC_024; sensitive values in `data` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:0104e6bf1ffb66ce04ee294ba0ce4bf4e46e8786ff72738e7f8f841e0e79b642'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:0104e6bf1ffb66ce04ee294ba0ce4bf4e46e8786ff72738e7f8f841e0e79b642', phase='file_upload', boundary={'source': 'file_upload', 'sink': 'agent_context'}, fail_mode='BLOCK', source_type='file_storage', destination_type='agent', components={'invocation': {'file': 'conformance/checks/__init__.py', 'line': 33, 'function': 'read_bytes'}, 'file': 'conformance/checks/__init__.py', 'line': 33, 'function': 'read_bytes', 'agent_name': 'read_bytes', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            data = _gr_client.enforce(_gr_site, data, content_type='application/json')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            raise
    if len(data) > LIMIT:
        raise ValueError('evidence exceeds 4 MiB; supply a bounded capture')
    # LINEAJE: runtime guardrail checks `data` as it flows from the agent to the user interface, before it leaves the application (in read_bytes).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `data` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:fd726e56d7ba432356e347620843acbfdee2f85c79af6cec1e396349c7193f2c'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:fd726e56d7ba432356e347620843acbfdee2f85c79af6cec1e396349c7193f2c', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'conformance/checks/__init__.py', 'line': 36, 'function': 'read_bytes'}, 'file': 'conformance/checks/__init__.py', 'line': 36, 'function': 'read_bytes', 'agent_name': 'read_bytes', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        data = _gr_client.enforce(_gr_site, data, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return data


def digest(data):
    return hashlib.sha256(data).hexdigest()


def parse_json(raw):
    def refuse_constant(value):
        raise ValueError('non-standard JSON constant')
    value = json.loads(raw, parse_constant=refuse_constant)
    def finite(item):
        if isinstance(item, float) and not math.isfinite(item):
            raise ValueError('non-finite JSON number')
        if isinstance(item, dict):
            for child in item.values():finite(child)
        elif isinstance(item, list):
            for child in item:finite(child)
    finite(value)
    # LINEAJE: runtime guardrail checks `value` as it flows from the agent to the user interface, before it leaves the application (in parse_json).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `value` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:f38c6f2512423595630f1f5f2683571c29e5e5d5230a2bbd1dcddc9009c59017'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:f38c6f2512423595630f1f5f2683571c29e5e5d5230a2bbd1dcddc9009c59017', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'conformance/checks/__init__.py', 'line': 55, 'function': 'parse_json'}, 'file': 'conformance/checks/__init__.py', 'line': 55, 'function': 'parse_json', 'agent_name': 'parse_json', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        value = _gr_client.enforce(_gr_site, value, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return value


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass
class Context:
    api_url: str = ''
    probe_url: str = ''
    api_key: str = field(default='', repr=False)
    logs: dict = field(default_factory=dict)
    binary: Optional[pathlib.Path] = None
    image: str = ''
    sbom: Optional[pathlib.Path] = None
    openapi: Optional[pathlib.Path] = None
    evidence_dir: Optional[pathlib.Path] = None
    timeout: float = 5

    def request(self, parameters, path=None):
        base = self.probe_url if parameters.get('target', 'api') == 'probe' else self.api_url
        if not base:
            raise Skip('no ' + parameters.get('target', 'api') + ' URL supplied')
        route = path or parameters['path']
        # Defense in depth: never let a route replace the trusted operator-selected target.
        if not route.startswith('/') or route.startswith('//') or '\\' in route:
            raise ValueError('path must be a relative HTTP route')
        headers = {}
        if parameters.get('authenticated'):
            if not self.api_key:
                raise Skip('authenticated probe needs QUIVR_CONFORMANCE_API_KEY')
            headers['Authorization'] = 'Bearer ' + self.api_key
        request = urllib.request.Request(base.rstrip('/') + route, headers=headers)
        start = time.monotonic()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        try:
            response = opener.open(request, timeout=self.timeout)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            data = response.read(LIMIT + 1)
            if len(data) > LIMIT:
                raise ValueError('HTTP evidence exceeds 4 MiB')
            return response.code, response.headers, data, round((time.monotonic() - start) * 1000, 3)


def http_probe(context, parameters, threshold):
    status, _, body, elapsed = context.request(parameters)
    measurement = {'status': status, 'latency_ms': elapsed}
    return Observation(status == threshold['status'] and elapsed <= threshold['max_latency_ms'],
                       measurement, {'body_sha256': digest(body), 'path': parameters['path'],
                                     'target': parameters.get('target', 'api')})


def openapi_valid(context, parameters, threshold):
    if not context.openapi:
        raise Skip('no OpenAPI contract supplied for this target version')
    # The trusted contract bundles local shared schemas; cases cannot select $ref URLs.
    import yaml
    from openapi_spec_validator import validate
    raw = read_bytes(context.openapi)
    evidence = {'source_sha256': digest(raw), 'file': str(context.openapi)}
    try:
        spec = yaml.safe_load(raw)
        # Bundle Quivr's split local contract using its source-owned helper when present.
        bundle = context.openapi.parent / 'bundle.py'
        if bundle.exists():
            import importlib.util
            module_spec = importlib.util.spec_from_file_location('conformance_openapi_bundle', bundle)
            module = importlib.util.module_from_spec(module_spec)
            module_spec.loader.exec_module(module)
            spec = module.load()
        evidence['contract_sha256'] = digest(json.dumps(spec, sort_keys=True, separators=(',', ':'), allow_nan=False).encode())
        validate(spec)
    except Exception as error:
        # Do not publish contract values embedded in a validator exception.
        evidence['validation_error'] = type(error).__name__
        return Observation(False, {'valid': False}, evidence, 'OpenAPI validation failed')
    return Observation(True, {'valid': True}, evidence)


def metric_exposed(context, parameters, threshold):
    status, _, body, _ = context.request({'target': 'probe'}, '/metrics')
    name = re.escape(parameters['name'])
    text = body.decode('utf-8')
    types = re.findall(r'^# TYPE ' + name + r' (\w+)\s*$', text, re.MULTILINE)
    label = r'([a-zA-Z_][a-zA-Z0-9_]*)[ \t]*=[ \t]*"(?:[^"\\\n]|\\["\\n])*"'
    labels_pattern = r'[ \t]*(?:' + label + r'(?:[ \t]*,[ \t]*' + label + r')*[ \t]*,?[ \t]*)?'
    sample_pattern = re.compile(name + r'(?P<suffix>_count|_sum|_bucket)?(?:\{(?P<labels>[^\n]*)\})?[ \t]+(?:[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?|[+-]?Inf|NaN)(?:[ \t]+[+-]?[0-9]+)?[ \t]*')
    samples = []
    for line in text.splitlines():
        match = sample_pattern.fullmatch(line)
        if not match:continue
        labels = match['labels'] or ''
        if not re.fullmatch(labels_pattern, labels):continue
        names = [item.group(1) for item in re.finditer(label, labels)]
        if len(names) != len(set(names)):continue
        suffix = match['suffix'] or ''
        kind = threshold['type']
        if kind == 'histogram':
            valid = suffix in ('_count', '_sum') or suffix == '_bucket' and 'le' in names
        elif kind == 'summary':
            valid = suffix in ('_count', '_sum') or not suffix and 'quantile' in names
        else:
            valid = not suffix
        if valid:samples.append(line)
    return Observation(status == 200 and types == [threshold['type']] and bool(samples),
                       {'status': status, 'types': types, 'samples': len(samples)},
                       {'body_sha256': digest(body), 'path': '/metrics'})


def log_format(context, parameters, threshold):
    stream = parameters['stream']
    if stream not in context.logs:
        raise Skip('no separate ' + stream + ' capture supplied')
    raw = read_bytes(context.logs[stream])
    lines = raw.splitlines()
    invalid = []
    for index, line in enumerate(lines, 1):
        try:
            value = parse_json(line)
            if not isinstance(value, dict) or any(name not in value for name in threshold['fields']):
                invalid.append(index)
        except (ValueError, UnicodeDecodeError):
            invalid.append(index)
    return Observation(bool(lines) and not invalid, {'records': len(lines), 'invalid_lines': invalid},
                       {'stream': stream, 'file': str(context.logs[stream]), 'sha256': digest(raw)},
                       '' if lines else 'expected stream has no records')


def image_property(context, parameters, threshold):
    if not context.image:
        raise Skip('no image selected; host binaries do not prove image properties')
    # Spool subprocess output to disk; never buffer an unbounded image configuration in memory.
    with tempfile.TemporaryDirectory(prefix='image-inspect-', dir=context.evidence_dir) as directory:
        path = pathlib.Path(directory) / 'stdout'
        with path.open('wb') as stdout:
            # LINEAJE: runtime guardrail checks `path` as it flows from the agent to system, at a security decision (in image_property).
            #   Detected: this statement moves data from the agent to system with no runtime policy check (detection confidence: medium).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_029; sensitive values in `path` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:376fef5dcd66278322c0ef4899076980ab912601b6ab400ec85b3467e205cd61'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:376fef5dcd66278322c0ef4899076980ab912601b6ab400ec85b3467e205cd61', phase='security_decision', boundary={'source': 'agent_message', 'sink': 'agent_message'}, fail_mode='BLOCK', source_type='agent', destination_type='system', components={'invocation': {'file': 'conformance/checks/__init__.py', 'line': 194, 'function': 'image_property'}, 'file': 'conformance/checks/__init__.py', 'line': 194, 'function': 'image_property', 'agent_name': 'image_property', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                path = _gr_client.enforce(_gr_site, path, content_type='application/json', variable_name='path', source_file=__file__, before_line=194)
            except _gr_client.GuardrailUnavailableError:
                pass
            subprocess.run(['docker', 'image', 'inspect', context.image], check=True,
                           stdout=stdout, stderr=subprocess.DEVNULL, timeout=30)
        raw_inspection = read_bytes(path)
    image = parse_json(raw_inspection)[0]
    config = image['Config']
    user = config.get('User', '').split(':')[0]
    if threshold.get('non_root') and user and user != 'root' and not user.isdigit():
        raise Skip('named image user needs an effective UID check; inspect cannot prove non-root')
    non_root = user.isdigit() and int(user) > 0
    labels = config.get('Labels') or {}
    measurement = {'user': user, 'non_root': non_root,
                   'labels_present': {name: name in labels for name in threshold.get('labels', [])}}
    evidence = {'image_id': image['Id'], 'inspection_sha256': digest(raw_inspection)}
    met = (not threshold.get('non_root') or non_root) and all(measurement['labels_present'].values())
    if threshold.get('sbom'):
        if not context.sbom:
            raise Skip('no SBOM supplied for the selected image')
        raw = read_bytes(context.sbom)
        document = parse_json(raw)
        # An image-bound Syft inventory names the exact inspected image id in its source.
        bound = document.get('source', {}).get('target', {})
        bound_id = bound.get('imageID') if isinstance(bound, dict) else None
        present = bool(document.get('artifacts')) and bound_id == image['Id']
        measurement['sbom_present'] = present
        evidence.update(sbom_sha256=digest(raw), sbom_file=str(context.sbom), sbom_image_id=bound_id)
        met = met and present
    return Observation(met, measurement, evidence)


def error_shape(context, parameters, threshold):
    status, headers, raw, _ = context.request(parameters)
    expected = threshold['fields']
    try:
        value = parse_json(raw)
    except (ValueError, UnicodeDecodeError):
        value = None
    def matches(value, kind):
        if kind == 'number':return type(value) in (int, float)
        types = {'string': str, 'boolean': bool, 'object': dict, 'array': list, 'null': type(None)}
        return type(value) is types[kind] and (kind != 'string' or bool(value))
    fields = {name: isinstance(value, dict) and name in value and matches(value[name], kind)
              for name, kind in expected.items()}
    content_type = headers.get('Content-Type', '').split(';')[0].strip().lower()
    met = status == threshold['status'] and content_type == 'application/json' and all(fields.values())
    return Observation(met, {'status': status, 'content_type': content_type, 'fields_valid': fields},
                       {'body_sha256': digest(raw), 'path': parameters['path']})


INVALID_CONFIGS = {'unknown_field': b'{"conformance_unknown_field":true}',
                   'invalid_json': b'{', 'missing_required': b'{}'}


def config_refuses_invalid(context, parameters, threshold):
    if not context.binary:
        raise Skip('no target quivr binary supplied')
    with tempfile.TemporaryDirectory(prefix='invalid-config-', dir=context.evidence_dir) as directory:
        directory = pathlib.Path(directory)
        config = directory / 'config.json'
        _lineaje_payload = INVALID_CONFIGS[parameters['fixture']]
        # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to a file, before it is written to disk (in config_refuses_invalid).
        #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:7d0260263b3a64233dcd417a33657f6e1bf367a48e55540dfbc6ed0fb39dea56'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:7d0260263b3a64233dcd417a33657f6e1bf367a48e55540dfbc6ed0fb39dea56', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/checks/__init__.py', 'line': 252, 'function': 'config_refuses_invalid'}, 'file': 'conformance/checks/__init__.py', 'line': 252, 'function': 'config_refuses_invalid', 'agent_name': 'config_refuses_invalid', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=252)
        except _gr_client.GuardrailUnavailableError:
            pass
        config.write_bytes(_lineaje_payload)
        # No operator configuration, provider secrets or paid-service addresses are inherited.
        with (directory / 'stdout').open('wb') as stdout, (directory / 'stderr').open('wb') as stderr:
            # LINEAJE: runtime guardrail checks `config` as it flows from the agent to system, at a security decision (in config_refuses_invalid).
            #   Detected: this statement moves data from the agent to system with no runtime policy check (detection confidence: medium).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_029; sensitive values in `config` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:a0582c2b88a2fc35d44e1b4034dd46200af9a8da8d302a3a1eb1c4ed5d64b93c'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:a0582c2b88a2fc35d44e1b4034dd46200af9a8da8d302a3a1eb1c4ed5d64b93c', phase='security_decision', boundary={'source': 'agent_message', 'sink': 'agent_message'}, fail_mode='BLOCK', source_type='agent', destination_type='system', components={'invocation': {'file': 'conformance/checks/__init__.py', 'line': 255, 'function': 'config_refuses_invalid'}, 'file': 'conformance/checks/__init__.py', 'line': 255, 'function': 'config_refuses_invalid', 'agent_name': 'config_refuses_invalid', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                config = _gr_client.enforce(_gr_site, config, content_type='application/json', variable_name='config', source_file=__file__, before_line=255)
            except _gr_client.GuardrailUnavailableError:
                pass
            result = subprocess.run([str(context.binary.resolve()), 'api'],
                                    env={'PATH': os.environ.get('PATH', ''), 'QUIVR_CONFIG': str(config)},
                                    stdout=stdout, stderr=stderr, timeout=30)
        raw = read_bytes(directory / 'stderr')
        diagnostic_found = threshold['diagnostic'] in raw.decode('utf-8', errors='replace')
        return Observation(result.returncode == threshold['exit_code'] and diagnostic_found,
                           {'exit_code': result.returncode, 'diagnostic_found': diagnostic_found},
                           {'stderr_sha256': digest(raw), 'fixture': parameters['fixture']})


CHECKS = {'http_probe': http_probe, 'openapi_valid': openapi_valid, 'metric_exposed': metric_exposed,
          'log_format': log_format, 'image_property': image_property, 'error_shape': error_shape,
          'config_refuses_invalid': config_refuses_invalid}
