#!/usr/bin/env python3
"""Verify real public ingestion/search and retention before/after service restarts."""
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
import hashlib
import http.cookiejar
import json
import os
from pathlib import Path
import time
import urllib.request
import uuid


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['before', 'after'])
    parser.add_argument('--url', required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    args = parser.parse_args()
    jar = http.cookiejar.CookieJar()
    client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    def call(path, data=None):
        # LINEAJE: runtime guardrail checks `data` as it flows from the agent to an external endpoint, before it leaves the application (in call).
        #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `data` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:16d85ecc0134514a4bde2a30d5c4cb0e1aaebc259bc4fb2e7f4b26debe67d16c'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:16d85ecc0134514a4bde2a30d5c4cb0e1aaebc259bc4fb2e7f4b26debe67d16c', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/railway/check_public.py', 'line': 23, 'function': 'main.call'}, 'file': 'deploy/railway/check_public.py', 'line': 23, 'function': 'call', 'agent_name': 'call', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            data = _gr_client.enforce(_gr_site, data, content_type='application/json', variable_name='data', source_file=__file__, before_line=23)
        except _gr_client.GuardrailUnavailableError:
            pass
        request = urllib.request.Request(args.url.rstrip('/') + path,
            data=None if data is None else json.dumps(data).encode(),
            headers={'Content-Type': 'application/json'})
        with client.open(request, timeout=30) as response:
            return json.load(response)
    call('/demo/login', {'password': os.environ['QUIVR_DEMO_PASSWORD']})
    assert any(c.secure and c.has_nonstandard_attr('HttpOnly') for c in jar), 'Expected Secure HttpOnly session'
    corpus = call('/demo/session')['corpus_id']
    if args.phase == 'before':
        identity = uuid.uuid4().hex
        text = f'La bibliothèque de Quivr conserve les notes de voyage.\n\nÉtoile 🌟 : départ pour Marseille, puis la Corse. Repère {identity}.'
        receipt = call('/v0/records', {'idempotency_key': identity,
            'source': {'corpus_id': corpus, 'namespace': 'web-demo', 'record_key': identity},
            'content': {'kind': 'text', 'text': text}})
        deadline = time.monotonic() + 120
        while not (receipt.get('availability', {}).get('searchable') and receipt['processing']['state'] == 'idle'):
            if time.monotonic() > deadline:
                raise RuntimeError('Ingestion/enrichment did not become ready')
            time.sleep(1)
            receipt = call('/v0/ingestion-receipts/' + receipt['receipt_id'])
        evidence = {'url': args.url, 'corpus_id': corpus, 'receipt_id': receipt['receipt_id'],
            'record_id': receipt['record_id'], 'version_id': receipt['version_id'], 'text': text, 'identity': identity}
    else:
        evidence = json.loads(args.evidence.read_text())
        assert corpus == evidence['corpus_id'], 'Corpus changed across restart'
    version = call(f"/v0/records/{evidence['record_id']}/versions/{evidence['version_id']}")
    assert version['manifest']['parts'][0]['content']['text'] == evidence['text']
    for mode in ['lexical', 'semantic', 'hybrid']:
        response = call('/v0/search', {'corpus_ids': [corpus], 'query': evidence['identity'], 'mode': mode, 'profile': 'default', 'limit': 10})
        assert any(item['version_id'] == evidence['version_id'] for item in response['items']), mode + ' lost the version'
    evidence[args.phase] = {'status': 'passed', 'checked_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'source_sha256': hashlib.sha256(evidence['text'].encode()).hexdigest(), 'modes': ['lexical', 'semantic', 'hybrid'], 'secure_session': True}
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    # LINEAJE: runtime guardrail checks `evidence` as it flows from the agent to an external endpoint, before it leaves the application (in main).
    #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: medium).
    #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `evidence` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:660e3b8d4e3a9027a7e0075dd1b0560d53accbded3ff7c911276fa1188ca5c27'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:660e3b8d4e3a9027a7e0075dd1b0560d53accbded3ff7c911276fa1188ca5c27', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/railway/check_public.py', 'line': 56, 'function': 'main'}, 'file': 'deploy/railway/check_public.py', 'line': 56, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        evidence = _gr_client.enforce(_gr_site, evidence, content_type='application/json', variable_name='evidence', source_file=__file__, before_line=56)
    except _gr_client.GuardrailUnavailableError:
        pass
    _lineaje_payload = json.dumps(evidence, ensure_ascii=False, indent=2)
    # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to a file, before it is written to disk (in main).
    #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:f7c1200c61e46ed757c7265a37bb10450e439ca5fb434ae7f2891eebff9e9f7e'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:f7c1200c61e46ed757c7265a37bb10450e439ca5fb434ae7f2891eebff9e9f7e', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'deploy/railway/check_public.py', 'line': 56, 'function': 'main'}, 'file': 'deploy/railway/check_public.py', 'line': 56, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=56)
    except _gr_client.GuardrailUnavailableError:
        pass
    args.evidence.write_text(_lineaje_payload)
    _lineaje_payload = args.phase + ': public ingestion/source/search verification passed'
    # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
    #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:f96d0199c04215c23586fcef23128b3cd806d04865b3fe699241c8c1d303060d'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:f96d0199c04215c23586fcef23128b3cd806d04865b3fe699241c8c1d303060d', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/railway/check_public.py', 'line': 57, 'function': 'main'}, 'file': 'deploy/railway/check_public.py', 'line': 57, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    print(_lineaje_payload)


if __name__ == '__main__':
    main()
