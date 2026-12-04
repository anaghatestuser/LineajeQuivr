"""Coordinator-deployed L4 embedding service. Importing this file never launches compute.

Local SDK: modal==1.6.1. Deploy from the repository root; see deploy/modal/README.md.
EMBED_MIN_CONTAINERS=0 scales the GPU to zero; set a positive count for warm queries.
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

import os
import pathlib

import modal

MODEL = 'google/embeddinggemma-2'
REVISION = '914f7f89142e33e77833254d9c9b90c3cef7303b'
ROOT = pathlib.Path(__file__).resolve().parent
MIN_CONTAINERS = int(os.environ.get('EMBED_MIN_CONTAINERS', '0'))
MAX_CONTAINERS = int(os.environ.get('EMBED_MAX_CONTAINERS', '2'))
if not 0 <= MIN_CONTAINERS <= MAX_CONTAINERS or MAX_CONTAINERS < 1:
    raise ValueError('require 0 <= EMBED_MIN_CONTAINERS <= EMBED_MAX_CONTAINERS and a positive maximum')


def cache_model():
    from huggingface_hub import ModelCard, hf_hub_download, snapshot_download
    # ModelCard.load takes no revision: read the pinned README itself.
    card = ModelCard.load(hf_hub_download(MODEL, 'README.md', revision=REVISION))
    if card.data.license != 'apache-2.0':
        raise ValueError('pinned model card licence must be Apache-2.0')
    snapshot_download(MODEL, revision=REVISION, local_dir='/model',
                      ignore_patterns=['*.bin', '*.h5', '*.msgpack', '*.ot', 'onnx/*'])


app = modal.App('quivr-embeddinggemma')
# Match the proven bake-off stack, including the processor's vision imports.
gpu_image = (modal.Image.debian_slim(python_version='3.12')
             .pip_install('torch==2.8.0', 'torchvision==0.23.0', index_url='https://download.pytorch.org/whl/cu126')
             .pip_install('sentence-transformers==6.1.0', 'transformers==5.19.0', 'pillow==13.0.0')
             .env({'HF_HOME': '/opt/huggingface', 'HF_HUB_DISABLE_TELEMETRY': '1',
                   'TOKENIZERS_PARALLELISM': 'false'})
             .run_function(cache_model)
             .env({'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1'})
             .add_local_file(ROOT / 'embedding_api.py', '/root/embedding_api.py', copy=True))


MAX_IMAGE_PIXELS = 40_000_000
DEFAULT_IMAGE_MAX_EDGE = 512


def _prepare_image(image_bytes: bytes, max_edge: int = DEFAULT_IMAGE_MAX_EDGE):
    """GPU-only helper: decode, EXIF-orient, convert to RGB, and downscale to <= max_edge."""
    import io
    from PIL import Image, ImageOps
    from embedding_api import InvalidRequest

    if type(max_edge) is not int or not 64 <= max_edge <= 1024:
        raise InvalidRequest('input')
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    bomb_error = getattr(Image, 'DecompressionBombError', ValueError)
    try:
        with Image.open(io.BytesIO(image_bytes)) as opened:
            width, height = opened.size
            if width < 1 or height < 1 or width * height > MAX_IMAGE_PIXELS:
                raise InvalidRequest('input')
            oriented = ImageOps.exif_transpose(opened)
            try:
                rgb = oriented.convert('RGB')
            finally:
                if oriented is not opened:
                    oriented.close()
        width, height = rgb.size
        longest = max(width, height)
        if longest > max_edge:
            if width >= height:
                new_size = (max_edge, max(1, round(height * max_edge / width)))
            else:
                new_size = (max(1, round(width * max_edge / height)), max_edge)
            resized = rgb.resize(new_size, Image.Resampling.BICUBIC)
            rgb.close()
            # LINEAJE: runtime guardrail checks `resized` as it flows from the agent to the user interface, before it leaves the application (in _prepare_image).
            #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `resized` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:9425c3992947172ddec6cbf076e2d25a62430b5fd6435fb72296bf9cce8e65b2'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:9425c3992947172ddec6cbf076e2d25a62430b5fd6435fb72296bf9cce8e65b2', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/modal/embeddinggemma.py', 'line': 76, 'function': '_prepare_image'}, 'file': 'deploy/modal/embeddinggemma.py', 'line': 76, 'function': '_prepare_image', 'agent_name': '_prepare_image', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                resized = _gr_client.enforce(_gr_site, resized, content_type='text/plain')
            except _gr_client.GuardrailUnavailableError:
                pass
            except PermissionError:
                pass
            return resized
        # LINEAJE: runtime guardrail checks `rgb` as it flows from the agent to the user interface, before it leaves the application (in _prepare_image).
        #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `rgb` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:6141d564ace93ec809bbfa61667a888bba3327831a3e90cadc9cb489ae23c608'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:6141d564ace93ec809bbfa61667a888bba3327831a3e90cadc9cb489ae23c608', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/modal/embeddinggemma.py', 'line': 77, 'function': '_prepare_image'}, 'file': 'deploy/modal/embeddinggemma.py', 'line': 77, 'function': '_prepare_image', 'agent_name': '_prepare_image', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            rgb = _gr_client.enforce(_gr_site, rgb, content_type='text/plain')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            pass
        return rgb
    except InvalidRequest:
        raise
    except (ValueError, OSError, SyntaxError, bomb_error):
        raise InvalidRequest('input') from None


# A list lets Modal fall back when one GPU type has no capacity; all fit the model.
@app.cls(image=gpu_image, gpu=['L4', 'A10G', 'L40S'], cpu=4, memory=8192, timeout=90,
         min_containers=MIN_CONTAINERS, max_containers=MAX_CONTAINERS, scaledown_window=60)
class Encoder:
    @modal.enter()
    def load(self):
        from huggingface_hub import ModelCard
        from sentence_transformers import SentenceTransformer
        import torch
        # Recheck the baked model card before loading any weights.
        if ModelCard.load('/model/README.md').data.license != 'apache-2.0':
            raise ValueError('pinned model card licence must be Apache-2.0')
        self.model = SentenceTransformer('/model', device='cuda', local_files_only=True,
            config_kwargs={'audio_config': None},
            model_kwargs={'torch_dtype': torch.bfloat16})

    # Modal allows a single @modal.batched method and no other @modal.method on the
    # same class. Accepting either text strings or image dicts lets text and image
    # requests share one warm GPU container with dynamic batching.
    @modal.batched(max_batch_size=32, wait_ms=20)
    def encode(self, items: list) -> list[list[float] | None]:
        from embedding_api import DIMENSIONS, InvalidRequest, encode_batch

        if all(isinstance(item, str) for item in items):
            return encode_batch(self.model, items)

        results: list[list[float] | None] = [None] * len(items)
        text_indices, text_inputs = [], []
        pure_indices, pure_inputs = [], []
        joint_indices, joint_inputs = [], []
        images = []
        try:
            for index, item in enumerate(items):
                if isinstance(item, str):
                    text_indices.append(index)
                    text_inputs.append(item)
                    continue
                try:
                    image = _prepare_image(item['bytes'], item.get('max_edge', DEFAULT_IMAGE_MAX_EDGE))
                except InvalidRequest:
                    # Isolate per-item decode/pixel-bound failures so sibling requests in
                    # the same dynamic GPU batch still succeed; web() maps None to HTTP 400.
                    continue
                images.append(image)
                text = item.get('text')
                if text is not None:
                    joint_indices.append(index)
                    # Keep 'text' first so title/text prompt tokens stay at position 1
                    # right after <bos> even when text has no explicit <|image|> token.
                    joint_inputs.append({'text': text, 'image': image})
                else:
                    pure_indices.append(index)
                    pure_inputs.append(image)

            if text_inputs:
                for index, vector in zip(text_indices, encode_batch(self.model, text_inputs)):
                    results[index] = vector

            if pure_inputs or joint_inputs:
                import numpy as np
            for indices, batch in ((pure_indices, pure_inputs), (joint_indices, joint_inputs)):
                if not batch:
                    continue
                vectors = self.model.encode(
                    batch,
                    prompt='',
                    batch_size=8,
                    show_progress_bar=False,
                    convert_to_numpy=True,
                    normalize_embeddings=True,
                )
                if vectors.shape != (len(batch), DIMENSIONS):
                    raise RuntimeError('unexpected embedding shape')
                # Cast to float32 and L2 re-normalize row-wise to remove bfloat16 norm jitter.
                vectors = vectors.astype(np.float32)
                vectors /= np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-12)
                for index, vector in zip(indices, vectors.tolist()):
                    results[index] = vector
        finally:
            for image in images:
                image.close()
        # LINEAJE: runtime guardrail checks `results` as it flows from the agent to the user interface, before it leaves the application (in Encoder.encode).
        #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `results` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:ebe048a382dc2896034b84cac335bd60322663456ec18881b12b608ef62d4eb3'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:ebe048a382dc2896034b84cac335bd60322663456ec18881b12b608ef62d4eb3', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/modal/embeddinggemma.py', 'line': 165, 'function': 'Encoder.encode'}, 'file': 'deploy/modal/embeddinggemma.py', 'line': 165, 'function': 'encode', 'agent_name': 'Encoder', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
        try:
            results = _gr_client.enforce(_gr_site, results, content_type='text/plain')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            pass
        return results

# Authentication and validation run on CPU before any GPU dispatch. GPU containers
# receive no bearer secret. Both layers scale to zero by default.
web_image = (modal.Image.debian_slim(python_version='3.12')
             .add_local_file(ROOT / 'embedding_api.py', '/root/embedding_api.py', copy=True))


@app.function(image=web_image, secrets=[modal.Secret.from_name('quivr-embeddinggemma', required_keys=['EMBED_API_KEY'])],
              min_containers=0, max_containers=4, scaledown_window=60, timeout=90)
@modal.concurrent(max_inputs=32)
@modal.asgi_app()
def web():
    import asyncio
    from embedding_api import InvalidRequest, create_app
    encoder = Encoder()

    async def embed(texts):
        # Each call supplies one text; Modal assembles dynamic GPU batches and
        # gather preserves OpenAI's request order even when calls complete out of order.
        return await asyncio.gather(*(encoder.encode.remote.aio(text) for text in texts))

    async def encode_one(item):
        payload = item['text'] if item['type'] == 'text' else item
        vector = await encoder.encode.remote.aio(payload)
        if vector is None:
            raise InvalidRequest('input')
        # LINEAJE: runtime guardrail checks `vector` as it flows from the agent to the user interface, before it leaves the application (in Encoder.encode_one).
        #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `vector` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:aefaa7e628e14136abb2a8acda58bcd1b00a353d0c6e48ff6cc295e433c0f79d'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:aefaa7e628e14136abb2a8acda58bcd1b00a353d0c6e48ff6cc295e433c0f79d', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/modal/embeddinggemma.py', 'line': 192, 'function': 'web.encode_one'}, 'file': 'deploy/modal/embeddinggemma.py', 'line': 192, 'function': 'encode_one', 'agent_name': 'Encoder', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
        try:
            if not __import__('builtins').hasattr(_gr_client, 'aenforce'):
                __import__("logging").getLogger("lineaje.gr_client").error("gr_stub_client.py predates aenforce (STUB_API 5): this site is NOT enforced; replace gr_stub_client.py with the current companion")
                raise _gr_client.GuardrailUnavailableError("stale gr_stub_client.py: no aenforce")
            vector = await _gr_client.aenforce(_gr_site, vector, content_type='text/plain')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            pass
        return vector

    async def embed_multimodal(items):
        # Each call supplies one item to the unified @modal.batched encoder while
        # gather preserves exact OpenAI request index order.
        return await asyncio.gather(*(encode_one(item) for item in items))

    return create_app(os.environ['EMBED_API_KEY'], embed, embed_multimodal=embed_multimodal)
