"""Unit tests for deploy/modal/embeddinggemma.py multimodal encoding behavior."""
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

import importlib.util
import math
import pathlib
import struct
import sys
import types
import unittest
from unittest.mock import patch

MODAL_DIR = pathlib.Path(__file__).resolve().parent
EMBEDDING_API_PATH = MODAL_DIR / 'embedding_api.py'
EMBEDDINGGEMMA_PATH = MODAL_DIR / 'embeddinggemma.py'


def _load_embedding_api():
    spec = importlib.util.spec_from_file_location('embedding_api', EMBEDDING_API_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # LINEAJE: runtime guardrail checks `module` as it flows from the agent to the user interface, before it leaves the application (in _load_embedding_api).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `module` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:538668f8a9f2ecbc04768c90ecf4ddba9d8cc63e84c2e52c3ce6ab266ca66b9c'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:538668f8a9f2ecbc04768c90ecf4ddba9d8cc63e84c2e52c3ce6ab266ca66b9c', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/modal/test_embeddinggemma.py', 'line': 20, 'function': '_load_embedding_api'}, 'file': 'deploy/modal/test_embeddinggemma.py', 'line': 20, 'function': '_load_embedding_api', 'agent_name': '_load_embedding_api', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        module = _gr_client.enforce(_gr_site, module, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return module


def _load_embeddinggemma():
    class FakeImage:
        def __getattr__(self, _name):
            return lambda *args, **kwargs: self

    class FakeApp:
        def __init__(self, name):
            self.name = name

        def cls(self, **kwargs):
            return lambda target: target

        def function(self, **kwargs):
            return lambda target: target

    fake_modal = types.ModuleType('modal')
    fake_modal.App = FakeApp
    fake_modal.Image = types.SimpleNamespace(debian_slim=lambda **kwargs: FakeImage())
    fake_modal.Secret = types.SimpleNamespace(from_name=lambda *args, **kwargs: ('secret', args, kwargs))
    fake_modal.enter = lambda: (lambda fn: fn)
    fake_modal.batched = lambda **kwargs: (lambda fn: fn)
    fake_modal.concurrent = lambda **kwargs: (lambda fn: fn)
    fake_modal.asgi_app = lambda: (lambda fn: fn)

    spec = importlib.util.spec_from_file_location('embeddinggemma_unit_test', EMBEDDINGGEMMA_PATH)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {'modal': fake_modal}):
        spec.loader.exec_module(module)
    # LINEAJE: runtime guardrail checks `module` as it flows from the agent to the user interface, before it leaves the application (in _load_embeddinggemma).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `module` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:38bf0f37d8751a5dce7d65c51e8ee358ed837b8c7002af8e9176fad04ba5f209'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:38bf0f37d8751a5dce7d65c51e8ee358ed837b8c7002af8e9176fad04ba5f209', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/modal/test_embeddinggemma.py', 'line': 51, 'function': '_load_embeddinggemma'}, 'file': 'deploy/modal/test_embeddinggemma.py', 'line': 51, 'function': '_load_embeddinggemma', 'agent_name': '_load_embeddinggemma', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        module = _gr_client.enforce(_gr_site, module, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return module


def _f32(value: float) -> float:
    return struct.unpack('<f', struct.pack('<f', float(value)))[0]


class _FakeFloat32Array:
    """Minimal float32 2D array shim when numpy is not installed."""

    def __init__(self, rows, dtype='float64'):
        self._rows = [list(row) for row in rows]
        self.dtype = dtype
        cols = len(self._rows[0]) if self._rows else 0
        self.shape = (len(self._rows), cols)

    def astype(self, dtype):
        if dtype == 'float32':
            return _FakeFloat32Array([[_f32(v) for v in row] for row in self._rows], dtype='float32')
        return _FakeFloat32Array(self._rows, dtype=dtype)

    def __itruediv__(self, other):
        if isinstance(other, _FakeFloat32Array):
            for r_idx, row in enumerate(self._rows):
                denom = other._rows[r_idx][0]
                self._rows[r_idx] = [_f32(v / denom) if self.dtype == 'float32' else v / denom for v in row]
            return self
        raise TypeError('unsupported divisor')

    def tolist(self):
        return [list(row) for row in self._rows]


def _fake_numpy_module():
    np_mod = types.ModuleType('numpy')
    np_mod.float32 = 'float32'

    def norm(arr, axis=None, keepdims=False):
        if axis != 1 or not keepdims:
            raise ValueError('expected axis=1, keepdims=True')
        out = [[math.sqrt(sum(v * v for v in row))] for row in arr._rows]
        return _FakeFloat32Array(out, dtype=arr.dtype)

    def maximum(arr, floor):
        out = [[max(v, floor) for v in row] for row in arr._rows]
        return _FakeFloat32Array(out, dtype=arr.dtype)

    np_mod.linalg = types.SimpleNamespace(norm=norm)
    np_mod.maximum = maximum
    # LINEAJE: runtime guardrail checks `np_mod` as it flows from the agent to the user interface, before it leaves the application (in _fake_numpy_module).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `np_mod` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:3fd8a85f4f328a8b4a67d6313499adb87cd70030b22e77367b7b5ecd1448d4e7'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:3fd8a85f4f328a8b4a67d6313499adb87cd70030b22e77367b7b5ecd1448d4e7', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/modal/test_embeddinggemma.py', 'line': 100, 'function': '_fake_numpy_module'}, 'file': 'deploy/modal/test_embeddinggemma.py', 'line': 100, 'function': '_fake_numpy_module', 'agent_name': '_fake_numpy_module', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        np_mod = _gr_client.enforce(_gr_site, np_mod, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return np_mod


class _FakePILImage:
    def __init__(self, size=(256, 256)):
        self.size = size
        self.closed = False

    def close(self):
        self.closed = True


class EmbeddingGemmaMultimodalTest(unittest.TestCase):
    def test_joint_key_order_and_float32_l2_renormalization(self):
        api = _load_embedding_api()
        module = _load_embeddinggemma()

        try:
            import numpy as np
            use_real_numpy = True
        except ModuleNotFoundError:
            np = _fake_numpy_module()
            use_real_numpy = False

        encode_calls = []
        raw_dtypes = []

        def _make_array(rows):
            if use_real_numpy:
                return np.asarray(rows, dtype=np.float16)
            return _FakeFloat32Array(rows, dtype='bfloat16')

        class _TrackingArray:
            def __init__(self, inner):
                self._inner = inner
                self.shape = inner.shape

            def astype(self, dtype):
                raw_dtypes.append(dtype)
                return self._inner.astype(dtype)

        class FakeModel:
            def encode(self, batch, **kwargs):
                encode_calls.append(list(batch))
                rows = []
                for idx, entry in enumerate(batch):
                    row = [0.0] * api.DIMENSIONS
                    if isinstance(entry, dict):
                        # Simulated bfloat16 +0.26% norm jitter (norm ~ 1.0026).
                        row[0] = 0.6 * 1.0026
                        row[1] = 0.8 * 1.0026
                    elif idx == 0:
                        # Simulated bfloat16 -0.26% norm jitter (norm ~ 0.9974).
                        row[0] = 0.8 * 0.9974
                        row[1] = 0.6 * 0.9974
                    else:
                        # All-zero vector exercises the 1e-12 denominator floor.
                        pass
                    rows.append(row)
                return _TrackingArray(_make_array(rows))

        encoder = module.Encoder()
        encoder.model = FakeModel()
        items = [
            {'bytes': b'pure-1', 'max_edge': 512},
            {'bytes': b'joint-1', 'max_edge': 512, 'text': 'title: Harbour | text: Fishing boats at dusk'},
            {'bytes': b'pure-zero', 'max_edge': 512},
        ]

        patch_mods = {'embedding_api': api}
        if not use_real_numpy:
            patch_mods['numpy'] = np

        with patch.dict(sys.modules, patch_mods), \
             patch.object(module, '_prepare_image', side_effect=lambda raw, edge=512: _FakePILImage()):
            # LINEAJE: runtime guardrail checks `items` as it flows from the RAG pipeline to embedding model, before it is sent to the model (in FakeModel).
            #   Detected: this statement moves data from the RAG pipeline to embedding model with no runtime policy check (detection confidence: medium).
            #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `items` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:accc930d0cd7ffde275a63b9b0d83b8e374d117ff1362c66593d2cddc67b4f71'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:accc930d0cd7ffde275a63b9b0d83b8e374d117ff1362c66593d2cddc67b4f71', phase='pre_model', boundary={'source': 'rag_pipeline', 'sink': 'embedding_model'}, fail_mode='ALLOW_WITH_AUDIT', source_type='rag_pipeline', destination_type='embedding_model', components={'invocation': {'file': 'deploy/modal/test_embeddinggemma.py', 'line': 175, 'function': 'EmbeddingGemmaMultimodalTest.test_joint_key_order_and_float32_l2_renormalization'}, 'file': 'deploy/modal/test_embeddinggemma.py', 'line': 175, 'agent_name': 'FakeModel', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                items = _gr_client.enforce(_gr_site, items, content_type='application/json', variable_name='items', source_file=__file__, before_line=175)
            except _gr_client.GuardrailUnavailableError:
                pass
            vectors = encoder.encode(items)

        self.assertEqual(len(encode_calls), 2)
        pure_batch, joint_batch = encode_calls[0], encode_calls[1]
        self.assertEqual(len(pure_batch), 2)
        self.assertEqual(len(joint_batch), 1)

        # Verify joint dict puts 'text' strictly before 'image'.
        self.assertEqual(list(joint_batch[0].keys()), ['text', 'image'])
        self.assertEqual(joint_batch[0]['text'], 'title: Harbour | text: Fishing boats at dusk')

        # Verify float32 cast was invoked for both pure and joint batches.
        self.assertEqual(raw_dtypes, [np.float32, np.float32])

        # Verify row-wise L2 re-normalization restores unit length and handles zero rows safely.
        norm_pure = math.sqrt(sum(v * v for v in vectors[0]))
        norm_joint = math.sqrt(sum(v * v for v in vectors[1]))
        self.assertAlmostEqual(norm_pure, 1.0, places=5)
        self.assertAlmostEqual(norm_joint, 1.0, places=5)
        self.assertAlmostEqual(vectors[0][0], 0.8, places=3)
        self.assertAlmostEqual(vectors[0][1], 0.6, places=3)
        self.assertAlmostEqual(vectors[1][0], 0.6, places=3)
        self.assertAlmostEqual(vectors[1][1], 0.8, places=3)
        self.assertTrue(all(math.isfinite(v) and v == 0.0 for v in vectors[2]))


if __name__ == '__main__':
    unittest.main()
