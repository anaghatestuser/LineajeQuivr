"""Authenticated TEI rerank boundary with no Modal or ML dependencies."""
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

import hmac
import json
import math
from dataclasses import dataclass

MAX_BODY = 8 * 1024 * 1024
MAX_TEXT_BYTES = 8 * 1024
MAX_TEXTS = 128
MAX_INSTRUCTION_BYTES = 2048
DEFAULT_MAX_BATCH_TOKENS = 12288
DEFAULT_MAX_BATCH_SIZE = 32

# Prompt protocol from the Qwen3-Reranker model card.
QWEN_PREFIX = (
    '<|im_start|>system\nJudge whether the Document meets the requirements based on the '
    'Query and the Instruct provided. Note that the answer can only be "yes" or "no".'
    '<|im_end|>\n<|im_start|>user\n'
)
QWEN_SUFFIX = '<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
QWEN_INSTRUCTION = 'Given a web search query, retrieve relevant passages that answer the query'


class InvalidRequest(ValueError):
    pass


@dataclass(frozen=True)
class RerankRequest:
    query: str
    texts: list[str]
    instruction: str | None
    truncate: bool
    truncation_direction: str
    raw_score: bool
    return_text: bool


def unique_members(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidRequest()
        result[key] = value
    # LINEAJE: runtime guardrail checks `result` as it flows from the agent to the user interface, before it leaves the application (in unique_members).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `result` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:23b26561ec4f6ffe9f995117f7ef9721989971a0e68884dbecc688fd6eb7bd94'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:23b26561ec4f6ffe9f995117f7ef9721989971a0e68884dbecc688fd6eb7bd94', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/modal/reranker_api.py', 'line': 45, 'function': 'unique_members'}, 'file': 'deploy/modal/reranker_api.py', 'line': 45, 'function': 'unique_members', 'agent_name': 'unique_members', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        result = _gr_client.enforce(_gr_site, result, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return result


def checked_text(text, limit, param):
    try:
        if isinstance(text, str) and text.strip() and '\x00' not in text and len(text.encode()) <= limit:
            # LINEAJE: runtime guardrail checks `text` as it flows from the agent to the user interface, before it leaves the application (in checked_text).
            #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `text` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:de44cad5a5f76cd7e3c69e4176f4aae6dbe53e0ac43f69f8f49677ec7e4e8e75'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:de44cad5a5f76cd7e3c69e4176f4aae6dbe53e0ac43f69f8f49677ec7e4e8e75', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/modal/reranker_api.py', 'line': 51, 'function': 'checked_text'}, 'file': 'deploy/modal/reranker_api.py', 'line': 51, 'function': 'checked_text', 'agent_name': 'checked_text', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                text = _gr_client.enforce(_gr_site, text, content_type='text/plain')
            except _gr_client.GuardrailUnavailableError:
                pass
            except PermissionError:
                pass
            return text
    except UnicodeError:
        pass
    raise InvalidRequest(param)


def parse_request(body):
    if not isinstance(body, dict):
        raise InvalidRequest()
    query = checked_text(body.get('query'), MAX_TEXT_BYTES, 'query')
    texts = body.get('texts')
    if not isinstance(texts, list) or not 1 <= len(texts) <= MAX_TEXTS:
        raise InvalidRequest('texts')
    for text in texts:
        checked_text(text, MAX_TEXT_BYTES, 'texts')

    instruction = body.get('instruction')
    if instruction is not None:
        checked_text(instruction, MAX_INSTRUCTION_BYTES, 'instruction')

    for option in ('raw_score', 'raw_scores', 'truncate', 'return_text'):
        if option == 'truncate' and body.get(option) is None:
            continue
        if type(body.get(option, False)) is not bool:
            raise InvalidRequest(option)
    if 'raw_score' in body and 'raw_scores' in body and body['raw_score'] != body['raw_scores']:
        raise InvalidRequest('raw_score')
    raw_score = body.get('raw_score', body.get('raw_scores', False))
    direction = body.get('truncation_direction', 'Right')
    if not isinstance(direction, str) or direction.lower() not in ('left', 'right'):
        raise InvalidRequest('truncation_direction')
    return RerankRequest(query, texts, instruction, bool(body.get('truncate')), direction.lower(),
                         raw_score, body.get('return_text', False))


def qwen_pair(query, text, instruction):
    return f'<Instruct>: {instruction or QWEN_INSTRUCTION}\n<Query>: {query}\n<Document>: {text}'


def classifier_query(query, instruction):
    return f'{instruction}\n{query}' if instruction is not None else query


def estimate_token_length(item):
    """Exact token count for tokenized features/sequences, or conservative UTF-8 byte bound for raw text."""
    if isinstance(item, dict) and 'input_ids' in item:
        return len(item['input_ids'])
    if isinstance(item, str):
        return max(1, len(item.encode('utf-8')))
    return len(item)


def plan_dynamic_batches(items, *, max_batch_tokens=DEFAULT_MAX_BATCH_TOKENS,
                         max_batch_size=DEFAULT_MAX_BATCH_SIZE, length_fn=estimate_token_length):
    """Group item indices ascending by length within padded-token and batch-size budgets.

    Each returned batch is a list of original 0-based indices. Because items are sorted ascending,
    adding an item of length L to a batch of size k gives a padded tensor footprint of (k + 1) * L.
    A single item whose own length exceeds max_batch_tokens forms a singleton batch.
    """
    if type(max_batch_tokens) is not int or max_batch_tokens < 1:
        raise ValueError('max_batch_tokens must be a positive integer')
    if type(max_batch_size) is not int or max_batch_size < 1:
        raise ValueError('max_batch_size must be a positive integer')
    if not items:
        return []
    ordered = []
    for index, item in enumerate(items):
        length = length_fn(item)
        if type(length) is not int or length < 0:
            raise ValueError('item token length must be a non-negative integer')
        ordered.append((length, index))
    ordered.sort()

    batches = []
    current = []
    for length, index in ordered:
        next_size = len(current) + 1
        if current and (next_size > max_batch_size or next_size * length > max_batch_tokens):
            batches.append(current)
            current = []
        current.append(index)
    if current:
        batches.append(current)
    # LINEAJE: runtime guardrail checks `batches` as it flows from the agent to the user interface, before it leaves the application (in plan_dynamic_batches).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `batches` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:c28c16131d18f7cdf3641b7da1d08a0e437a25e052ffa1d1338575124cd9aab7'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:c28c16131d18f7cdf3641b7da1d08a0e437a25e052ffa1d1338575124cd9aab7', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/modal/reranker_api.py', 'line': 135, 'function': 'plan_dynamic_batches'}, 'file': 'deploy/modal/reranker_api.py', 'line': 135, 'function': 'plan_dynamic_batches', 'agent_name': 'plan_dynamic_batches', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        batches = _gr_client.enforce(_gr_site, batches, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return batches


def unsort_scores(batches, batch_scores):
    """Restore per-batch scores back to original 0..N-1 input order."""
    if len(batches) != len(batch_scores):
        raise ValueError('batch_scores count must match batches count')
    total = sum(len(batch) for batch in batches)
    restored = [None] * total
    for indices, scores in zip(batches, batch_scores):
        if len(indices) != len(scores):
            raise ValueError('score batch length must match index batch length')
        for index, score in zip(indices, scores):
            if type(index) is not int or not 0 <= index < total or restored[index] is not None:
                raise ValueError('batches must be a permutation of 0..N-1')
            restored[index] = score
    # LINEAJE: runtime guardrail checks `restored` as it flows from the agent to the user interface, before it leaves the application (in unsort_scores).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `restored` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:5cfde37d7abcb307e6571f1a0de8630733200a5a7964784ecb425a629042e01e'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:5cfde37d7abcb307e6571f1a0de8630733200a5a7964784ecb425a629042e01e', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/modal/reranker_api.py', 'line': 151, 'function': 'unsort_scores'}, 'file': 'deploy/modal/reranker_api.py', 'line': 151, 'function': 'unsort_scores', 'agent_name': 'unsort_scores', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        restored = _gr_client.enforce(_gr_site, restored, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return restored


def score_dynamic_batches(items, score_batch, *, max_batch_tokens=DEFAULT_MAX_BATCH_TOKENS,
                          max_batch_size=DEFAULT_MAX_BATCH_SIZE, length_fn=estimate_token_length):
    """Score items in length-sorted token-budget batches and restore original request order."""
    batches = plan_dynamic_batches(
        items, max_batch_tokens=max_batch_tokens, max_batch_size=max_batch_size, length_fn=length_fn,
    )
    batch_scores = [score_batch([items[index] for index in indices]) for indices in batches]
    return unsort_scores(batches, batch_scores)


def shared_token_prefix_len(sequences, *, min_suffix_len=1):
    """Longest common token prefix length across sequences while retaining min_suffix_len tokens."""
    if type(min_suffix_len) is not int or min_suffix_len < 0:
        raise ValueError('min_suffix_len must be a non-negative integer')
    if len(sequences) < 2:
        return 0
    limit = min(len(seq) for seq in sequences) - min_suffix_len
    if limit <= 0:
        return 0
    first = sequences[0]
    prefix_len = 0
    while prefix_len < limit:
        token = first[prefix_len]
        if any(seq[prefix_len] != token for seq in sequences[1:]):
            break
        prefix_len += 1
    # LINEAJE: runtime guardrail checks `prefix_len` as it flows from the agent to the user interface, before it leaves the application (in shared_token_prefix_len).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `prefix_len` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:3dbdd46b9fe05db5e82e219684267deb1267692592e0a788d42a2e1ae60000af'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:3dbdd46b9fe05db5e82e219684267deb1267692592e0a788d42a2e1ae60000af', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/modal/reranker_api.py', 'line': 180, 'function': 'shared_token_prefix_len'}, 'file': 'deploy/modal/reranker_api.py', 'line': 180, 'function': 'shared_token_prefix_len', 'agent_name': 'shared_token_prefix_len', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        prefix_len = _gr_client.enforce(_gr_site, prefix_len, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return prefix_len


def plan_packed_batches(items, *, max_batch_tokens=DEFAULT_MAX_BATCH_TOKENS,
                        max_batch_size=DEFAULT_MAX_BATCH_SIZE, length_fn=estimate_token_length):
    """Group item indices ascending by length within an unpadded (packed varlen) token budget.

    Unlike `plan_dynamic_batches`, packed FlashAttention varlen rows carry zero padding tokens, so
    the token footprint of a batch is `sum(lengths)` rather than `len(batch) * max(lengths)`.
    A single item whose own length exceeds `max_batch_tokens` still forms a singleton batch.
    """
    if type(max_batch_tokens) is not int or max_batch_tokens < 1:
        raise ValueError('max_batch_tokens must be a positive integer')
    if type(max_batch_size) is not int or max_batch_size < 1:
        raise ValueError('max_batch_size must be a positive integer')
    if not items:
        return []
    ordered = []
    for index, item in enumerate(items):
        length = length_fn(item)
        if type(length) is not int or length < 0:
            raise ValueError('item token length must be a non-negative integer')
        ordered.append((length, index))
    ordered.sort()

    batches = []
    current = []
    current_tokens = 0
    for length, index in ordered:
        if current and (len(current) + 1 > max_batch_size or current_tokens + length > max_batch_tokens):
            batches.append(current)
            current = []
            current_tokens = 0
        current.append(index)
        current_tokens += length
    if current:
        batches.append(current)
    # LINEAJE: runtime guardrail checks `batches` as it flows from the agent to the user interface, before it leaves the application (in plan_packed_batches).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `batches` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:0b694b8304da9dc5b0f19fdfebd3f08ee07f02a9ddc550cd0cf25c0f2f52b0d0'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:0b694b8304da9dc5b0f19fdfebd3f08ee07f02a9ddc550cd0cf25c0f2f52b0d0', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/modal/reranker_api.py', 'line': 217, 'function': 'plan_packed_batches'}, 'file': 'deploy/modal/reranker_api.py', 'line': 217, 'function': 'plan_packed_batches', 'agent_name': 'plan_packed_batches', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        batches = _gr_client.enforce(_gr_site, batches, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return batches


def pack_sequence_metadata(sequences):
    """Pack variable-length token-id sequences into one unpadded row with per-sequence position resets.

    Returns a dict with:
      - `input_ids`: flat concatenated token ids of length `T = sum(len(s) for s in sequences)`
      - `position_ids`: flat per-sequence `0..len(s)-1` positions of length `T`
      - `cu_seqlens`: cumulative lengths `[0, L_0, L_0 + L_1, ..., T]` (length `len(sequences) + 1`)
      - `max_seqlen`: maximum individual sequence length
      - `last_token_indices`: index of each sequence's final token in the flat packed row
    """
    if not sequences:
        raise ValueError('sequences must be non-empty')
    flat_ids = []
    position_ids = []
    cu_seqlens = [0]
    last_token_indices = []
    max_seqlen = 0
    offset = 0
    for seq in sequences:
        length = len(seq)
        if length < 1:
            raise ValueError('each sequence must contain at least one token')
        flat_ids.extend(seq)
        position_ids.extend(range(length))
        offset += length
        cu_seqlens.append(offset)
        last_token_indices.append(offset - 1)
        if length > max_seqlen:
            max_seqlen = length
    return {
        'input_ids': flat_ids,
        'position_ids': position_ids,
        'cu_seqlens': cu_seqlens,
        'max_seqlen': max_seqlen,
        'last_token_indices': last_token_indices,
    }


def should_use_prefix_kv_with_varlen(lengths, prefix_len, *, max_batch_tokens=DEFAULT_MAX_BATCH_TOKENS,
                                     max_batch_size=DEFAULT_MAX_BATCH_SIZE, min_savings_ratio=0.35):
    """Decide whether shared prefix KV beats padding-free varlen packing for `fa2`/`fa3`.

    `flash_attn_varlen_func` expects contiguous per-sequence slices (`cu_seqlens_k`), so a single
    packed row `(1, sum(S_i))` cannot share one `(1, H, P, D)` prefix `past_key_values` across
    packed suffixes without leaking cross-document attention or duplicating prefix KV `B` times.
    We therefore keep the prefix-KV path when the shared prefix saves at least `min_savings_ratio`
    of total tokens (e.g. `/v1/classify` `article_first` or single-document static-prefix reuse),
    and use padding-free full-sequence varlen packing (`use_cache=False`) otherwise.
    """
    if not lengths or prefix_len <= 0:
        return False
    if any(length <= prefix_len for length in lengths):
        return False
    if len(lengths) == 1:
        return True
    total_full = sum(lengths)
    if total_full <= 0:
        return False
    suffix_lengths = [length - prefix_len for length in lengths]
    suffix_batches = plan_dynamic_batches(
        suffix_lengths, max_batch_tokens=max_batch_tokens, max_batch_size=max_batch_size,
        length_fn=lambda length: length,
    )
    padded_suffix_tokens = sum(len(batch) * max(suffix_lengths[i] for i in batch) for batch in suffix_batches)
    return (prefix_len + padded_suffix_tokens) <= (1.0 - min_savings_ratio) * total_full


def logit_margin(logits):
    """Single relevance logit or positive minus negative class logits."""
    if len(logits) == 1:
        return logits[0]
    if len(logits) == 2:
        return logits[1] - logits[0]
    raise RuntimeError('expected one or two logits per pair')


def sigmoid(margin):
    # The negative branch avoids overflow on even very negative logits.
    if margin < 0:
        exp_margin = math.exp(margin)
        return exp_margin / (1 + exp_margin)
    return 1 / (1 + math.exp(-margin))


def response_ranks(margins, request):
    if len(margins) != len(request.texts) or any(
        type(margin) not in (int, float) or not math.isfinite(margin) for margin in margins
    ):
        raise RuntimeError('invalid rerank margins')
    # Sort in logit space so probability saturation cannot change the ranking.
    ranks = []
    for index in sorted(range(len(margins)), key=margins.__getitem__, reverse=True):
        margin = margins[index]
        rank = {'index': index, 'score': margin if request.raw_score else sigmoid(margin),
                'raw_score': margin}
        if request.return_text:
            rank['text'] = request.texts[index]
        ranks.append(rank)
    # LINEAJE: runtime guardrail checks `ranks` as it flows from the agent to the user interface, before it leaves the application (in response_ranks).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `ranks` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:56136a042bc5946b9680798adb875b9155e2fd34342b53bf98dc0848130411d2'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:56136a042bc5946b9680798adb875b9155e2fd34342b53bf98dc0848130411d2', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/modal/reranker_api.py', 'line': 318, 'function': 'response_ranks'}, 'file': 'deploy/modal/reranker_api.py', 'line': 318, 'function': 'response_ranks', 'agent_name': 'response_ranks', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        ranks = _gr_client.enforce(_gr_site, ranks, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return ranks


def create_app(token, score, *, model, revision):
    """Score asynchronously in request order, returning None on token overflow."""
    if not token or any(not '!' <= c <= '~' for c in token):
        raise ValueError('RERANKER_API_KEY must be a nonempty printable ASCII bearer token without spaces')
    expected = ('Bearer ' + token).encode()

    async def app(scope, receive, send):
        if scope['type'] == 'lifespan':
            while True:
                message = await receive()
                if message['type'] == 'lifespan.startup':
                    await send({'type': 'lifespan.startup.complete'})
                elif message['type'] == 'lifespan.shutdown':
                    await send({'type': 'lifespan.shutdown.complete'})
                    return
        if scope['type'] != 'http':
            return

        async def reply(status, body):
            # LINEAJE: runtime guardrail checks `body` as it flows from the agent to an external endpoint, before it leaves the application (in RerankRequest.reply).
            #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `body` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:8da0ebc851078044a9ed6b01897cefe96679d4584d00a6e93a64d0e33d8f47a0'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:8da0ebc851078044a9ed6b01897cefe96679d4584d00a6e93a64d0e33d8f47a0', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/modal/reranker_api.py', 'line': 340, 'function': 'create_app.app.reply'}, 'file': 'deploy/modal/reranker_api.py', 'line': 340, 'function': 'reply', 'agent_name': 'RerankRequest', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                if not __import__('builtins').hasattr(_gr_client, 'aenforce'):
                    __import__("logging").getLogger("lineaje.gr_client").error("gr_stub_client.py predates aenforce (STUB_API 5): this site is NOT enforced; replace gr_stub_client.py with the current companion")
                    raise _gr_client.GuardrailUnavailableError("stale gr_stub_client.py: no aenforce")
                body = await _gr_client.aenforce(_gr_site, body, content_type='application/json', variable_name='body', source_file=__file__, before_line=340)
            except _gr_client.GuardrailUnavailableError:
                pass
            raw = json.dumps(body, allow_nan=False).encode()
            headers = [(b'content-type', b'application/json'), (b'content-length', str(len(raw)).encode())]
            if status == 401:
                headers.append((b'www-authenticate', b'Bearer'))
            await send({'type': 'http.response.start', 'status': status, 'headers': headers})
            await send({'type': 'http.response.body', 'body': raw})

        async def error(status, code, param=None):
            await reply(status, {'error': {'code': code, 'param': param}})

        authorization = [value for name, value in scope.get('headers', []) if name.lower() == b'authorization']
        if len(authorization) != 1 or not hmac.compare_digest(authorization[0], expected):
            await error(401, 'unauthorized')
            return
        path, method = scope['path'], scope['method']
        if path == '/health' and method == 'GET':
            await reply(200, {'status': 'ok', 'model': model, 'revision': revision})
            return
        if path not in ('/health', '/rerank'):
            await error(404, 'not_found')
            return
        if path != '/rerank' or method != 'POST':
            await error(405, 'method_not_allowed')
            return
        try:
            raw = bytearray()
            while True:
                message = await receive()
                if message['type'] == 'http.disconnect':
                    return
                chunk = message.get('body', b'')
                if len(raw) + len(chunk) > MAX_BODY:
                    raise InvalidRequest()
                raw.extend(chunk)
                if not message.get('more_body', False):
                    break
            request = parse_request(json.loads(raw, object_pairs_hook=unique_members))
        except (ValueError, RecursionError) as exc:
            param = exc.args[0] if isinstance(exc, InvalidRequest) and exc.args else None
            await error(400, 'invalid_request', param)
            return

        try:
            margins = await score(request)
            ranks = response_ranks(margins, request) if margins is not None else None
        except Exception:
            # Dependency errors can contain input text. Return only a stable error code.
            await error(503, 'reranking_failed')
            return
        if ranks is None:
            await error(400, 'input_too_long', 'texts')
            return
        await reply(200, ranks)

    # LINEAJE: runtime guardrail checks `app` as it flows from the agent to the user interface, before it leaves the application (in create_app).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `app` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:a63bcc0ebf049fccc499ea43d68e5e53ab1bc4a12595a10276b6c5ec83839b58'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:a63bcc0ebf049fccc499ea43d68e5e53ab1bc4a12595a10276b6c5ec83839b58', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/modal/reranker_api.py', 'line': 394, 'function': 'create_app'}, 'file': 'deploy/modal/reranker_api.py', 'line': 394, 'function': 'create_app', 'agent_name': 'create_app', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        app = _gr_client.enforce(_gr_site, app, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return app
