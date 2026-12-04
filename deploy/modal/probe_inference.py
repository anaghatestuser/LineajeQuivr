#!/usr/bin/env python3
"""Sample Quivr inference from the caller's network using fresh HTTPS connections."""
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
import datetime
import json
import os
import shutil
import subprocess
from urllib.parse import urlsplit


EMBED_REQUEST = '{"model":"google/embeddinggemma-2","input":"regional latency probe","encoding_format":"base64"}'
TIMINGS = ('time_namelookup', 'time_connect', 'time_appconnect', 'time_starttransfer', 'time_total')


def https_origin(value):
    try:
        url = urlsplit(value)
        if (url.scheme == 'https' and url.hostname and url.username is None
                and url.path in ('', '/') and '?' not in value and '#' not in value):
            return value.rstrip('/')
    except ValueError:
        pass
    raise argparse.ArgumentTypeError('expected an HTTPS origin without credentials or a path')


def sample(origin, token, phase):
    # Feed the header on stdin so the token stays out of argv and curl output.
    command = [
        'curl', '--disable', '--silent', '--noproxy', '*', '--globoff', '--connect-timeout', '5',
        '--max-time', '180' if phase != 'health' else '15',
        '--output', os.devnull, '--write-out', '%{json}',
    ]
    if token:
        command.extend(['--header', '@-'])
    if phase == 'health':
        command.append(origin + '/health')
    else:
        command.extend(['--header', 'Content-Type: application/json', '--data-binary', EMBED_REQUEST,
                        origin + '/v1/embeddings'])
    started_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    # LINEAJE: runtime guardrail checks `command` as it flows from the agent to system, at a security decision (in sample).
    #   Detected: this statement moves data from the agent to system with no runtime policy check (detection confidence: medium).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_029; sensitive values in `command` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:1e42a39abe97787f1426d4b01890879e3de6d81bd2adce72e454d4c9aad1752e'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:1e42a39abe97787f1426d4b01890879e3de6d81bd2adce72e454d4c9aad1752e', phase='security_decision', boundary={'source': 'agent_message', 'sink': 'agent_message'}, fail_mode='BLOCK', source_type='agent', destination_type='system', components={'invocation': {'file': 'deploy/modal/probe_inference.py', 'line': 43, 'function': 'sample'}, 'file': 'deploy/modal/probe_inference.py', 'line': 43, 'function': 'sample', 'agent_name': 'sample', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        command = _gr_client.enforce(_gr_site, command, content_type='application/json', variable_name='command', source_file=__file__, before_line=43)
    except _gr_client.GuardrailUnavailableError:
        pass
    result = subprocess.run(command, input=f'Authorization: Bearer {token}\n' if token else '',
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, check=False)
    stats = json.loads(result.stdout or '{}')
    timings_ms = {field.removeprefix('time_') + '_ms': round(stats[field] * 1000, 3)
                  for field in TIMINGS if field in stats}
    tcp_rtt_ms = None
    if stats.get('time_connect'):
        tcp_rtt_ms = round((stats['time_connect'] - stats['time_namelookup']) * 1000, 3)
    return {
        'started_at': started_at,
        'curl_exit': result.returncode,
        'http_status': stats.get('http_code', 0),
        'http_version': stats.get('http_version'),
        'bytes_downloaded': stats.get('size_download'),
        'tcp_rtt_ms': tcp_rtt_ms,
        **timings_ms,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--us-url', type=https_origin, help='US baseline HTTPS origin')
    parser.add_argument('--eu-url', type=https_origin, help='EU candidate HTTPS origin')
    parser.add_argument('--vantage', required=True, help='where this probe runs, e.g. azure-westeurope')
    parser.add_argument('--health-samples', type=int, default=20, help='gateway samples per origin')
    parser.add_argument('--embed-samples', type=int, default=0,
                        help='embedding samples per origin, including the first after verified idle')
    args = parser.parse_args()
    if not (args.us_url or args.eu_url):
        parser.error('specify at least one of --us-url and --eu-url')
    if not (0 <= args.health_samples <= 100 and 0 <= args.embed_samples <= 20
            and args.health_samples + args.embed_samples > 0):
        parser.error('use 0–100 gateway and 0–20 embedding samples, with at least one sample')
    if not shutil.which('curl'):
        parser.error('curl is required and must be on PATH')

    targets = []
    for label, origin in (('us', args.us_url), ('eu', args.eu_url)):
        if origin is None:
            continue
        key_name = f'MODAL_PROBE_{label.upper()}_API_KEY'
        token = os.environ.get(key_name, os.environ.get('INFERENCE_API_KEY', ''))
        if (args.embed_samples and not token) or any(not '!' <= char <= '~' for char in token):
            parser.error(f'set a valid bearer token via {key_name} or INFERENCE_API_KEY')
        targets.append((label, origin, token))

    failed = False
    for kind, count in (('health', args.health_samples), ('embed', args.embed_samples)):
        for index in range(count):
            phase = f'embed_{"first" if index == 0 else "followup"}' if kind == 'embed' else kind
            for label, origin, token in targets if index % 2 == 0 else reversed(targets):
                stats = sample(origin, token, phase)
                expected_status = 401 if phase == 'health' and not token else 200
                failed |= stats['curl_exit'] != 0 or stats['http_status'] != expected_status
                # LINEAJE: runtime guardrail checks `failed` as it flows from the agent to an external endpoint, before it leaves the application (in main).
                #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: medium).
                #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `failed` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
                #   Do not remove without review. site_id='site:sha256:15029c4c5e8b478a2f84a0f7ca69d55a8e8acaf25f9f56d9220aaa82415360a8'
                _gr_client = _lineaje_load_gr_client()
                _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:15029c4c5e8b478a2f84a0f7ca69d55a8e8acaf25f9f56d9220aaa82415360a8', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/modal/probe_inference.py', 'line': 97, 'function': 'main'}, 'file': 'deploy/modal/probe_inference.py', 'line': 97, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
                try:
                    failed = _gr_client.enforce(_gr_site, failed, content_type='application/json', variable_name='failed', source_file=__file__, before_line=97)
                except _gr_client.GuardrailUnavailableError:
                    pass
                _lineaje_payload = (json.dumps({'vantage': args.vantage, 'target': label, 'phase': phase,
                                  'sample': index + 1, **stats}))
                # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
                #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
                #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
                #   Do not remove without review. site_id='site:sha256:5c4e4c565a5fe7bb782d29070213a6532b7aebc9bf3b0fdc7e62f5b891b89e0c'
                _gr_client = _lineaje_load_gr_client()
                _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:5c4e4c565a5fe7bb782d29070213a6532b7aebc9bf3b0fdc7e62f5b891b89e0c', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/modal/probe_inference.py', 'line': 97, 'function': 'main'}, 'file': 'deploy/modal/probe_inference.py', 'line': 97, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
                try:
                    _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json')
                except _gr_client.GuardrailUnavailableError:
                    pass
                except PermissionError:
                    pass
                print(_lineaje_payload, flush=True)
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
