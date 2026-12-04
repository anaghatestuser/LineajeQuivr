"""Owner test of the loopback query encoder's `encoding_format` wire.

Run from the repository root: python3 -m unittest deploy.cpu.text_encoder_test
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

import base64
import http.client
import json
import struct
import threading
import unittest

from deploy.cpu import text_encoder


# float32 values a decimal round trip could disturb, padded to the model width.
VECTOR = [0.1, -0.33333334, 1e-8, 3.1415927, -2.5e12, 0.7071068] + [0.0] * (text_encoder.DIMENSIONS - 6)
FLOAT32 = list(struct.unpack(f'<{text_encoder.DIMENSIONS}f', struct.pack(f'<{text_encoder.DIMENSIONS}f', *VECTOR)))


class _Rows:
    def __init__(self, rows):
        self._rows = rows
        self.shape = (len(rows), text_encoder.DIMENSIONS)

    def tolist(self):
        return self._rows


class _Model:
    def encode(self, texts, **_kwargs):
        return _Rows([FLOAT32[:] for _ in texts])


class EncodingFormatTest(unittest.TestCase):
    def setUp(self):
        self.server = text_encoder.create_server(_Model(), port=0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(2)

    def embed(self, **fields):
        body = {'model': text_encoder.MODEL, 'input': ['task: search result | query: harbor'], **fields}
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=2)
        try:
            # LINEAJE: runtime guardrail checks `body` as it flows from the agent to an external endpoint, before it leaves the application (in EncodingFormatTest.embed).
            #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `body` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:4573fce80426f8d1a57283ccc1575163e923209a94bfbae9393905fc2eba309f'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:4573fce80426f8d1a57283ccc1575163e923209a94bfbae9393905fc2eba309f', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/cpu/text_encoder_test.py', 'line': 49, 'function': 'EncodingFormatTest.embed'}, 'file': 'deploy/cpu/text_encoder_test.py', 'line': 49, 'function': 'embed', 'agent_name': 'EncodingFormatTest', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                body = _gr_client.enforce(_gr_site, body, content_type='application/json', variable_name='body', source_file=__file__, before_line=49)
            except _gr_client.GuardrailUnavailableError:
                pass
            connection.request('POST', '/v1/embeddings', body=json.dumps(body).encode(),
                               headers={'Content-Type': 'application/json'})
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def test_base64_answers_the_packed_float32_of_the_float_answer(self):
        status, floats = self.embed()
        self.assertEqual(status, 200)
        self.assertEqual(floats['data'][0]['embedding'], FLOAT32)
        status, explicit = self.embed(encoding_format='float')
        self.assertEqual((status, explicit), (200, floats))

        status, packed = self.embed(encoding_format='base64')
        self.assertEqual(status, 200)
        embedding = packed['data'][0]['embedding']
        self.assertIsInstance(embedding, str)
        raw = base64.b64decode(embedding, validate=True)
        self.assertEqual(len(raw), 4 * text_encoder.DIMENSIONS)
        self.assertEqual(list(struct.unpack(f'<{text_encoder.DIMENSIONS}f', raw)), FLOAT32)

    def test_unknown_encoding_format_is_refused(self):
        for value in ('binary', 1, None):
            status, body = self.embed(encoding_format=value)
            self.assertEqual(status, 400, value)
            self.assertEqual(body['error']['code'], 'invalid_request')


if __name__ == '__main__':
    unittest.main()
