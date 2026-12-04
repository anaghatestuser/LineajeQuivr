"""Owner tests for declarative input safety and evidence classification; no live stack."""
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
import io
from contextlib import redirect_stdout, redirect_stderr, nullcontext
import pathlib
import tempfile
import types
import sys
import unittest
from unittest.mock import patch, Mock, MagicMock

from conformance import runner
from conformance.checks import CHECKS, Context, Observation, Skip


class ConformanceTests(unittest.TestCase):
    def test_case_acceptance_and_rejection(self):
        # A typo or executable YAML must fail before any target starts. No previous owner exists.
        base = 'id: EX-001\ncheck: http_probe\nparameters: {path: /healthz, target: probe}\nthreshold: {status: 204, max_latency_ms: 100}\n'
        with tempfile.TemporaryDirectory() as directory:
            suite = pathlib.Path(directory)
            path = suite / 'case.yaml'
            for content, valid in [
                (base, True),
                (base.replace('status: 204', 'status: "204"'), False),
                (base.replace('/healthz', '//example.com'), False),
                (base + 'command: echo unsafe\n', False),
                (base + 'id: OTHER\n', False),
                ('!!python/object/apply:os.system [echo unsafe]', False),
                (base.replace('max_latency_ms: 100', 'max_latency_ms: .nan'), False),
                (base.replace('threshold: {status: 204, max_latency_ms: 100}', 'threshold: {}'), False),
                ('id: EX-001\ncheck: future_check\nparameters: {}\nthreshold: {}\n', False),
                ('id: EX-001\ncheck: future_check\nparameters: {}\nthreshold: {}\nmaintainer_ticket: https://example.com/issues/1\n', True),
            ]:
                with self.subTest(content=content):
                    # LINEAJE: runtime guardrail checks `content` as it flows from the agent to a file, before it is written to disk (in ConformanceTests.test_case_acceptance_and_rejection).
                    #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
                    #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `content` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
                    #   Do not remove without review. site_id='site:sha256:7fc2a00ffb12b7e24883c96616b5054c2ff4d2df0f3bc80caf02c0e3d1d4c281'
                    _gr_client = _lineaje_load_gr_client()
                    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:7fc2a00ffb12b7e24883c96616b5054c2ff4d2df0f3bc80caf02c0e3d1d4c281', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 36, 'function': 'ConformanceTests.test_case_acceptance_and_rejection'}, 'file': 'conformance/test_runner.py', 'line': 36, 'function': 'test_case_acceptance_and_rejection', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
                    try:
                        content = _gr_client.enforce(_gr_site, content, content_type='application/json', variable_name='content', source_file=__file__, before_line=36)
                    except _gr_client.GuardrailUnavailableError:
                        pass
                    path.write_text(content)
                    if valid:
                        self.assertEqual(len(runner.load_cases(suite)), 1)
                    else:
                        with self.assertRaises(ValueError):
                            runner.load_cases(suite)
            # LINEAJE: runtime guardrail checks `base` as it flows from the agent to a file, before it is written to disk (in ConformanceTests.test_case_acceptance_and_rejection).
            #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `base` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:a5ef8da61331b5e8fd6538845296935501c4f4695314f0d104243f8e0f7a87ff'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:a5ef8da61331b5e8fd6538845296935501c4f4695314f0d104243f8e0f7a87ff', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 42, 'function': 'ConformanceTests.test_case_acceptance_and_rejection'}, 'file': 'conformance/test_runner.py', 'line': 42, 'function': 'test_case_acceptance_and_rejection', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                base = _gr_client.enforce(_gr_site, base, content_type='application/json', variable_name='base', source_file=__file__, before_line=42)
            except _gr_client.GuardrailUnavailableError:
                pass
            path.write_text(base)
            # LINEAJE: runtime guardrail checks `base` as it flows from the agent to a file, before it is written to disk (in ConformanceTests.test_case_acceptance_and_rejection).
            #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `base` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:2f4097aa36be66262acf8925292bbf250346df16aa3ded1588c743c35e443f58'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:2f4097aa36be66262acf8925292bbf250346df16aa3ded1588c743c35e443f58', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 43, 'function': 'ConformanceTests.test_case_acceptance_and_rejection'}, 'file': 'conformance/test_runner.py', 'line': 43, 'function': 'test_case_acceptance_and_rejection', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                base = _gr_client.enforce(_gr_site, base, content_type='application/json', variable_name='base', source_file=__file__, before_line=43)
            except _gr_client.GuardrailUnavailableError:
                pass
            (suite / 'duplicate.yaml').write_text(base)
            with self.assertRaisesRegex(ValueError, 'duplicate requirement'):
                runner.load_cases(suite)
            (suite / 'duplicate.yaml').unlink()
            _lineaje_payload = 'id: EX-001\ncheck: future_check\nparameters: {}\nthreshold: {}\nmaintainer_ticket: https://example.com/issues/1\n'
            # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to a file, before it is written to disk (in ConformanceTests.test_case_acceptance_and_rejection).
            #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:154d9670906ffe61fa7ce31b113c0865d2155834d7c76acbfbb923981974db29'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:154d9670906ffe61fa7ce31b113c0865d2155834d7c76acbfbb923981974db29', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 47, 'function': 'ConformanceTests.test_case_acceptance_and_rejection'}, 'file': 'conformance/test_runner.py', 'line': 47, 'function': 'test_case_acceptance_and_rejection', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=47)
            except _gr_client.GuardrailUnavailableError:
                pass
            path.write_text(_lineaje_payload)
            with patch.dict(CHECKS, {'future_check': lambda *args: None}):
                with self.assertRaisesRegex(ValueError, 'registry'):
                    runner.load_cases(suite)
            # LINEAJE: runtime guardrail checks `base` as it flows from the agent to a file, before it is written to disk (in ConformanceTests.test_case_acceptance_and_rejection).
            #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `base` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:e879668016b9e55dbaf195e403de103ed342e6058412e5fc2fac30c3b56ab8f1'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:e879668016b9e55dbaf195e403de103ed342e6058412e5fc2fac30c3b56ab8f1', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 51, 'function': 'ConformanceTests.test_case_acceptance_and_rejection'}, 'file': 'conformance/test_runner.py', 'line': 51, 'function': 'test_case_acceptance_and_rejection', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                base = _gr_client.enforce(_gr_site, base, content_type='application/json', variable_name='base', source_file=__file__, before_line=51)
            except _gr_client.GuardrailUnavailableError:
                pass
            path.write_text(base)
            schema_root = suite / 'schema-root'
            schema_dir = schema_root / 'conformance/schema'
            schema_dir.mkdir(parents=True)
            schema = json.loads((runner.ROOT / 'conformance/schema/case.schema.json').read_text())
            schema['allOf'].extend([True, {'if': True, 'then': True}, {'properties': {'id': {'minLength': 2}}}])
            # LINEAJE: runtime guardrail checks `schema` as it flows from the agent to an external endpoint, before it leaves the application (in ConformanceTests.test_case_acceptance_and_rejection).
            #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: medium).
            #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `schema` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:a97c1e20a4c57c8ec24c524ceaf9746953e6c4879bb665974fdd349ef28b6f3d'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:a97c1e20a4c57c8ec24c524ceaf9746953e6c4879bb665974fdd349ef28b6f3d', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 57, 'function': 'ConformanceTests.test_case_acceptance_and_rejection'}, 'file': 'conformance/test_runner.py', 'line': 57, 'function': 'test_case_acceptance_and_rejection', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                schema = _gr_client.enforce(_gr_site, schema, content_type='application/json', variable_name='schema', source_file=__file__, before_line=57)
            except _gr_client.GuardrailUnavailableError:
                pass
            _lineaje_payload = json.dumps(schema)
            # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to a file, before it is written to disk (in ConformanceTests.test_case_acceptance_and_rejection).
            #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:4e888ecfe9f9f63a3ce3bc5e1fe7f01d19ebc2f8e9bcaee965e2921c4ade301e'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:4e888ecfe9f9f63a3ce3bc5e1fe7f01d19ebc2f8e9bcaee965e2921c4ade301e', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 57, 'function': 'ConformanceTests.test_case_acceptance_and_rejection'}, 'file': 'conformance/test_runner.py', 'line': 57, 'function': 'test_case_acceptance_and_rejection', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=57)
            except _gr_client.GuardrailUnavailableError:
                pass
            (schema_dir / 'case.schema.json').write_text(_lineaje_payload)
            with patch.object(runner, 'ROOT', schema_root):
                self.assertEqual(len(runner.load_cases(suite)), 1)

    def test_explicit_suite_selection_accepts_both_cli_spellings(self):
        # Argparse accepts --suite=name too; silently validating all suites is false success.
        for arguments in [['--suite', 'does-not-exist'], ['--suite=does-not-exist']]:
            with self.subTest(arguments=arguments), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(runner.main(['--validate', *arguments]), 2)

    def test_report_preserves_every_outcome_and_evidence(self):
        # Exceptions/skips must not stop later requirements or disappear from either report.
        def failed(context, parameters, threshold):
            raise OSError('target unreachable')
        def skipped(context, parameters, threshold):
            raise Skip('no image selected')
        checks = {
            'pass': lambda *args: Observation(True, 3, {'sha256': 'abc'}),
            'fail': lambda *args: Observation(False, 9, {'sha256': 'def'}),
            'error': failed, 'skip': skipped,
        }
        cases = [(pathlib.Path(f'{kind}.yaml'), {'id': kind, 'check': kind,
                  'parameters': {}, 'threshold': {'max': 5}})
                 for kind in ['pass', 'fail', 'error', 'skip', 'unknown']]
        with patch.dict(CHECKS, checks):
            results = runner.run_cases(cases, Context())
        self.assertEqual([r['status'] for r in results], ['met', 'not met', 'error', 'skipped', 'skipped'])
        self.assertEqual(results[-1]['reason'], 'needs check type unknown')
        with tempfile.TemporaryDirectory() as directory:
            runner.write_report(pathlib.Path(directory), {'results': results, 'version': 'abc',
                                'harness_working_tree_dirty': True, 'target': {'binary_sha256': '123'}})
            report = json.loads((pathlib.Path(directory) / 'report.json').read_text())
            markdown = (pathlib.Path(directory) / 'report.md').read_text()
            for result in report['results']:
                self.assertIn(result['case_file'], markdown)
                self.assertIn(result['status'], markdown)
                for field in ['measurement', 'threshold', 'evidence', 'reason']:
                    self.assertIn(field, result)
            self.assertIn('sha256', markdown)
            self.assertIn('needs check type unknown', markdown)
            self.assertIn('harness_working_tree_dirty', markdown)
            self.assertIn('binary_sha256', markdown)

    def test_setup_failure_retains_ticket_and_distinguishes_harness_provenance(self):
        # A failure before checks start must still explain every case, including future checks.
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            suite = root / 'conformance/suites/example'
            suite.mkdir(parents=True)
            schema = root / 'conformance/schema'
            schema.mkdir()
            _lineaje_payload = (runner.ROOT / 'conformance/schema/case.schema.json').read_bytes()
            # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to a file, before it is written to disk (in ConformanceTests.test_setup_failure_retains_ticket_and_distinguishes_harness_provenance).
            #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:4267bbb5c43aa0824ebc471e8297970f4ee8ae218fb323fce6fedd6bbf1a2186'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:4267bbb5c43aa0824ebc471e8297970f4ee8ae218fb323fce6fedd6bbf1a2186', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 108, 'function': 'ConformanceTests.test_setup_failure_retains_ticket_and_distinguishes_harness_provenance'}, 'file': 'conformance/test_runner.py', 'line': 108, 'function': 'test_setup_failure_retains_ticket_and_distinguishes_harness_provenance', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=108)
            except _gr_client.GuardrailUnavailableError:
                pass
            (schema / 'case.schema.json').write_bytes(_lineaje_payload)
            _lineaje_payload = 'id: EX-001\ncheck: future_check\nparameters: {}\nthreshold: {}\nmaintainer_ticket: https://example.com/issues/1\n'
            # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to a file, before it is written to disk (in ConformanceTests.test_setup_failure_retains_ticket_and_distinguishes_harness_provenance).
            #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:b9c81389de7e2cd60821711988de95256fd48bff089b710d45c0db8a17800694'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:b9c81389de7e2cd60821711988de95256fd48bff089b710d45c0db8a17800694', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 109, 'function': 'ConformanceTests.test_setup_failure_retains_ticket_and_distinguishes_harness_provenance'}, 'file': 'conformance/test_runner.py', 'line': 109, 'function': 'test_setup_failure_retains_ticket_and_distinguishes_harness_provenance', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=109)
            except _gr_client.GuardrailUnavailableError:
                pass
            (suite / 'future.yaml').write_text(_lineaje_payload)
            def git(*args):
                return ' M scripts/local.py' if args[0] == 'status' else 'harness-sha'
            with patch.object(runner, 'ROOT', root), patch.object(runner, 'git', side_effect=git), \
                 patch.object(runner, 'source_tree', return_value=nullcontext((root, 'source-sha', False))), \
                 patch.object(runner, 'target', side_effect=OSError('setup refused')), \
                 redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(runner.main(['--suite', 'example', '--version', 'HEAD', '--output', str(root / 'out')]), 1)
            report = json.loads((root / 'out/report.json').read_text())
            self.assertFalse(report['source_working_tree_dirty'])
            self.assertTrue(report['harness_working_tree_dirty'])
            self.assertEqual(report['results'][0]['maintainer_ticket'], 'https://example.com/issues/1')
            self.assertEqual(report['results'][0]['status'], 'skipped')
            self.assertEqual(report['run_error'], 'OSError')

    def test_cleanup_attempts_core_and_containers_after_plugin_failure(self):
        # Plugin refusal must not short-circuit unrelated owned-resource teardown.
        sys.path.insert(0, str(runner.ROOT / 'scripts'))
        import push_plugin
        stack = types.SimpleNamespace(state={}, save=Mock(), stop_processes=Mock(), compose=Mock())
        with patch.object(push_plugin, 'stop', side_effect=RuntimeError('still healthy')):
            errors = runner.stop_stack(stack)
        stack.stop_processes.assert_called_once()
        stack.compose.assert_called_once_with('down', '--volumes')
        self.assertEqual(errors, [{'component': 'push_source', 'error': 'RuntimeError'}])

    def test_http_measurements_use_status_latency_and_typed_error_fields(self):
        context = Context(api_url='http://127.0.0.1:1', probe_url='http://127.0.0.1:2')
        response = (401, {'Content-Type': 'application/json'}, b'{"code":"unauthorized","message":"refused"}', 12.5)
        with patch.object(Context, 'request', return_value=response):
            probe = CHECKS['http_probe'](context, {'path': '/v0/corpora'}, {'status': 401, 'max_latency_ms': 10})
            self.assertFalse(probe.met)
            self.assertEqual(probe.measurement['latency_ms'], 12.5)
            shape = CHECKS['error_shape'](context, {'path': '/v0/corpora'}, {'status': 401, 'fields': {'code': 'string', 'message': 'string'}})
            self.assertTrue(shape.met)
        for token in [b'NaN', b'Infinity', b'-Infinity', b'1e999']:
            with self.subTest(token=token), patch.object(Context, 'request', return_value=(401, {'Content-Type': 'application/json'}, b'{"score":' + token + b'}', 1)):
                self.assertFalse(CHECKS['error_shape'](context, {'path': '/v0/corpora'}, {'status': 401, 'fields': {'score': 'number'}}).met)
        with patch.object(Context, 'request', return_value=(401, {'Content-Type': 'text/html'}, b'{}', 1)):
            shape = CHECKS['error_shape'](context, {'path': '/v0/corpora'}, {'status': 401, 'fields': {'code': 'string'}})
            self.assertFalse(shape.met)

    def test_metric_requires_matching_type_and_valid_family_sample(self):
        context = Context()
        for kind, body, met in [
            ('counter', '# TYPE requests counter\n', False),
            ('counter', '# TYPE requests counter\nrequests garbage\n', False),
            ('counter', '# TYPE requests counter\nrequests{route="x"} 2\n', True),
            ('counter', '# TYPE requests counter\nrequests{garbage} 2\n', False),
            ('counter', '# TYPE requests counter\nrequests{route=unquoted} 2\n', False),
            ('counter', '# TYPE requests counter\nrequests{route="x",route="y"} 2\n', False),
            ('counter', '# TYPE requests counter\nrequests{route="x\\n\\\""} 2 123\n', True),
            ('counter', '# TYPE requests gauge\nrequests 2\n', False),
            ('histogram', '# TYPE requests histogram\nrequests 1\n', False),
            ('histogram', '# TYPE requests histogram\nrequests_bucket{le="1"} 2\n', True),
            ('histogram', '# TYPE requests histogram\nrequests_bucket 2\n', False),
            ('summary', '# TYPE requests summary\nrequests 1\n', False),
            ('summary', '# TYPE requests summary\nrequests{quantile="0.5"} 1\n', True),
            ('summary', '# TYPE requests summary\nrequests{route="x",quantile="0.5"} 1\n', True),
            ('summary', '# TYPE requests summary\nrequests_sum 3\n', True),
        ]:
            with self.subTest(kind=kind, body=body), patch.object(Context, 'request', return_value=(200, {}, body.encode(), 1)):
                self.assertEqual(CHECKS['metric_exposed'](context, {'name': 'requests'}, {'type': kind}).met, met)

    def test_isolated_setup_restores_signal_handler_on_constructor_and_selector_failures(self):
        sys.path.insert(0, str(runner.ROOT / 'scripts'))
        import local, normalizer_plugin
        import signal
        original = signal.getsignal(signal.SIGTERM)
        try:
            with patch.object(local.Stack, '__init__', side_effect=OSError('constructor refused')):
                with self.assertRaises(OSError):
                    with runner.target(Context(), runner.ROOT, isolated=True):pass
            self.assertIs(signal.getsignal(signal.SIGTERM), original)
            with patch.object(local.Stack, '__init__', return_value=None), \
                 patch.object(normalizer_plugin, 'select', side_effect=OSError('selector refused')), \
                 patch.object(runner, 'stop_stack', return_value=[]) as stop:
                with self.assertRaises(OSError):
                    with runner.target(Context(), runner.ROOT, isolated=True):pass
                stop.assert_called_once()
            self.assertIs(signal.getsignal(signal.SIGTERM), original)
        finally:
            signal.signal(signal.SIGTERM, original)

    def test_logs_require_nonempty_json_on_the_named_stream(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / 'stdout.log'
            context = Context(logs={'stdout': path})
            for data, met in [('', False), ('{"time":"now","level":"INFO","msg":"ready"}\n', True),
                              ('{"time":"now"}\n', False), ('plain text\n', False), ('{"time":NaN,"level":"INFO","msg":"ready"}\n', False)]:
                # LINEAJE: runtime guardrail checks `data` as it flows from the agent to a file, before it is written to disk (in ConformanceTests.test_logs_require_nonempty_json_on_the_named_stream).
                #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
                #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `data` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
                #   Do not remove without review. site_id='site:sha256:45d2ee8930b33d86629e79999c16d904aedadda5bd0700792aad79697176ea24'
                _gr_client = _lineaje_load_gr_client()
                _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:45d2ee8930b33d86629e79999c16d904aedadda5bd0700792aad79697176ea24', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 199, 'function': 'ConformanceTests.test_logs_require_nonempty_json_on_the_named_stream'}, 'file': 'conformance/test_runner.py', 'line': 199, 'function': 'test_logs_require_nonempty_json_on_the_named_stream', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
                try:
                    data = _gr_client.enforce(_gr_site, data, content_type='application/json', variable_name='data', source_file=__file__, before_line=199)
                except _gr_client.GuardrailUnavailableError:
                    pass
                path.write_text(data)
                result = CHECKS['log_format'](context, {'stream': 'stdout'}, {'fields': ['time', 'level', 'msg']})
                self.assertEqual(result.met, met)
            with self.assertRaises(Skip):
                CHECKS['log_format'](context, {'stream': 'stderr'}, {'fields': ['time']})

    def test_image_user_and_sbom_are_observed_not_assumed(self):
        context = Context(image='example.invalid/quivr:local')
        inspection = {'Id': 'sha256:123', 'Config': {'User': '10001:10001', 'Labels': {'org.opencontainers.image.version': '1'}}}
        with patch('conformance.checks.subprocess.run') as run:
            def output(*args, **kwargs):
                _lineaje_payload = [inspection]
                # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to an external endpoint, before it leaves the application (in ConformanceTests.output).
                #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: high).
                #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `_lineaje_payload` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
                #   Do not remove without review. site_id='site:sha256:15307c85baaa69f1f49bfd7f72e806de3c5ca71396a240380033568351d064f9'
                _gr_client = _lineaje_load_gr_client()
                _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:15307c85baaa69f1f49bfd7f72e806de3c5ca71396a240380033568351d064f9', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 210, 'function': 'ConformanceTests.test_image_user_and_sbom_are_observed_not_assumed'}, 'file': 'conformance/test_runner.py', 'line': 210, 'function': 'output', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
                try:
                    _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=210)
                except _gr_client.GuardrailUnavailableError:
                    pass
                raw = json.dumps(_lineaje_payload).encode()
                if 'stdout' in kwargs:kwargs['stdout'].write(raw)
                return run.return_value
            run.side_effect = output
            result = CHECKS['image_property'](context, {}, {'non_root': True, 'labels': ['org.opencontainers.image.version']})
            self.assertTrue(result.met)
            inspection['Config']['Labels']['org.opencontainers.image.version'] = ''
            self.assertTrue(CHECKS['image_property'](context, {}, {'labels': ['org.opencontainers.image.version']}).met)
            inspection['Config']['Labels']['oversized'] = 'x' * (4 * 1024 * 1024)
            with self.assertRaises(ValueError):
                CHECKS['image_property'](context, {}, {'non_root': True})
            del inspection['Config']['Labels']['oversized']
            inspection['Config']['User'] = '00:10001'
            self.assertFalse(CHECKS['image_property'](context, {}, {'non_root': True}).met)
            with self.assertRaises(Skip):
                CHECKS['image_property'](context, {}, {'sbom': True})
            with tempfile.TemporaryDirectory() as directory:
                context.sbom = pathlib.Path(directory) / 'sbom.json'
                for image_id, artifacts, met in [('sha256:123', [{'name': 'sample-component'}], True),
                                                 ('sha256:other', [{'name': 'sample-component'}], False),
                                                 ('sha256:123', [], False)]:
                    _lineaje_payload = json.dumps({'source': {'target': {'imageID': image_id}}, 'artifacts': artifacts})
                    # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to a file, before it is written to disk (in ConformanceTests.output).
                    #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
                    #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
                    #   Do not remove without review. site_id='site:sha256:e34a8a686322771b0890f897bcaa643e3f232ab78907c025d00b02d1efc157b4'
                    _gr_client = _lineaje_load_gr_client()
                    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:e34a8a686322771b0890f897bcaa643e3f232ab78907c025d00b02d1efc157b4', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 231, 'function': 'ConformanceTests.test_image_user_and_sbom_are_observed_not_assumed'}, 'file': 'conformance/test_runner.py', 'line': 231, 'function': 'output', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
                    try:
                        _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=231)
                    except _gr_client.GuardrailUnavailableError:
                        pass
                    context.sbom.write_text(_lineaje_payload)
                    self.assertEqual(CHECKS['image_property'](context, {}, {'sbom': True}).met, met)

    def test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document(self):
        # Invalid syntax is a failed requirement; formatting does not change the evaluated spec.
        with tempfile.TemporaryDirectory() as directory:
            context = Context(openapi=pathlib.Path(directory) / 'openapi.yaml')
            _lineaje_payload = 'openapi: ['
            # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to a file, before it is written to disk (in ConformanceTests.test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document).
            #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:4b9a13fe94662d2aa9b6bd222bf2b6edadaf49d1208770503dcac4b712d5bc31'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:4b9a13fe94662d2aa9b6bd222bf2b6edadaf49d1208770503dcac4b712d5bc31', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 238, 'function': 'ConformanceTests.test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document'}, 'file': 'conformance/test_runner.py', 'line': 238, 'function': 'test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=238)
            except _gr_client.GuardrailUnavailableError:
                pass
            context.openapi.write_text(_lineaje_payload)
            self.assertFalse(CHECKS['openapi_valid'](context, {}, {'valid': True}).met)
            spec = {'openapi': '3.0.3', 'info': {'title': 'Example', 'version': '1'}, 'paths': {}}
            # LINEAJE: runtime guardrail checks `spec` as it flows from the agent to an external endpoint, before it leaves the application (in ConformanceTests.test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document).
            #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: medium).
            #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `spec` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:deacda918dea8d3f835c8056b86b35d9293a786fa31ebece7601589033e42bdc'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:deacda918dea8d3f835c8056b86b35d9293a786fa31ebece7601589033e42bdc', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 241, 'function': 'ConformanceTests.test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document'}, 'file': 'conformance/test_runner.py', 'line': 241, 'function': 'test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                spec = _gr_client.enforce(_gr_site, spec, content_type='application/json', variable_name='spec', source_file=__file__, before_line=241)
            except _gr_client.GuardrailUnavailableError:
                pass
            _lineaje_payload = json.dumps(spec)
            # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to a file, before it is written to disk (in ConformanceTests.test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document).
            #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:fcd0e89936d7968954d7c9b368991fad28dcdaa6fcb99f83912646651c8cc766'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:fcd0e89936d7968954d7c9b368991fad28dcdaa6fcb99f83912646651c8cc766', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 241, 'function': 'ConformanceTests.test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document'}, 'file': 'conformance/test_runner.py', 'line': 241, 'function': 'test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=241)
            except _gr_client.GuardrailUnavailableError:
                pass
            context.openapi.write_text(_lineaje_payload)
            first = CHECKS['openapi_valid'](context, {}, {'valid': True})
            self.assertTrue(first.met)
            # LINEAJE: runtime guardrail checks `spec` as it flows from the agent to an external endpoint, before it leaves the application (in ConformanceTests.test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document).
            #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: medium).
            #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `spec` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:c2b0e7e9e60e11056d7dced5a422d75d4b2360715e463e10eb1786986959bbe0'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:c2b0e7e9e60e11056d7dced5a422d75d4b2360715e463e10eb1786986959bbe0', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 244, 'function': 'ConformanceTests.test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document'}, 'file': 'conformance/test_runner.py', 'line': 244, 'function': 'test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                spec = _gr_client.enforce(_gr_site, spec, content_type='application/json', variable_name='spec', source_file=__file__, before_line=244)
            except _gr_client.GuardrailUnavailableError:
                pass
            _lineaje_payload = json.dumps(spec, indent=2)
            # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to a file, before it is written to disk (in ConformanceTests.test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document).
            #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:a86fb5a7d5b72febd372f71679ad7232745e3153d484d9dd7a67063432da691b'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:a86fb5a7d5b72febd372f71679ad7232745e3153d484d9dd7a67063432da691b', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 244, 'function': 'ConformanceTests.test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document'}, 'file': 'conformance/test_runner.py', 'line': 244, 'function': 'test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=244)
            except _gr_client.GuardrailUnavailableError:
                pass
            context.openapi.write_text(_lineaje_payload)
            second = CHECKS['openapi_valid'](context, {}, {'valid': True})
            self.assertEqual(first.evidence['contract_sha256'], second.evidence['contract_sha256'])
            spec['info']['version'] = '2'
            # LINEAJE: runtime guardrail checks `spec` as it flows from the agent to an external endpoint, before it leaves the application (in ConformanceTests.test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document).
            #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: medium).
            #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `spec` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:dd3a9d6db8a24aaefd33994ba8d54320d75566360e2ef0e09e9098555b4eead2'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:dd3a9d6db8a24aaefd33994ba8d54320d75566360e2ef0e09e9098555b4eead2', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 248, 'function': 'ConformanceTests.test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document'}, 'file': 'conformance/test_runner.py', 'line': 248, 'function': 'test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                spec = _gr_client.enforce(_gr_site, spec, content_type='application/json', variable_name='spec', source_file=__file__, before_line=248)
            except _gr_client.GuardrailUnavailableError:
                pass
            _lineaje_payload = json.dumps(spec)
            # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to a file, before it is written to disk (in ConformanceTests.test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document).
            #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:b5b41a198f27208a7aa8534d5dd8d873b7561302f11f3b6ebe1d5ebc89e860d6'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:b5b41a198f27208a7aa8534d5dd8d873b7561302f11f3b6ebe1d5ebc89e860d6', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/test_runner.py', 'line': 248, 'function': 'ConformanceTests.test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document'}, 'file': 'conformance/test_runner.py', 'line': 248, 'function': 'test_openapi_invalid_syntax_is_unmet_and_evidence_identifies_evaluated_document', 'agent_name': 'ConformanceTests', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=248)
            except _gr_client.GuardrailUnavailableError:
                pass
            context.openapi.write_text(_lineaje_payload)
            self.assertNotEqual(first.evidence['contract_sha256'], CHECKS['openapi_valid'](context, {}, {'valid': True}).evidence['contract_sha256'])

    def test_probe_only_target_measures_selected_endpoint_without_stack(self):
        # A probe URL is sufficient for probe checks; stack setup would replace the endpoint.
        from contextlib import contextmanager
        @contextmanager
        def selected(context, source, isolated):
            if isolated:raise OSError('unexpected stack')
            yield context
        case = {'id': 'EX-001', 'check': 'http_probe', 'parameters': {'target': 'probe', 'path': '/healthz'},
                'threshold': {'status': 204, 'max_latency_ms': 100}}
        response = MagicMock(code=204, headers={})
        response.__enter__.return_value = response
        response.read.return_value = b''
        opener = Mock()
        opener.open.return_value = response
        with tempfile.TemporaryDirectory() as directory, patch.object(runner, 'target', selected), \
             patch.object(runner, 'load_cases', return_value=[(pathlib.Path('health.yaml'), case)]), \
             patch('conformance.checks.urllib.request.build_opener', return_value=opener), \
             patch('conformance.checks.time.monotonic', side_effect=[1, 1.001]), \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(runner.main(['--probe-url', 'http://127.0.0.1:9090', '--output', directory]), 0)
            report = json.loads((pathlib.Path(directory) / 'report.json').read_text())
            self.assertEqual(report['target_mode'], 'existing')
            self.assertEqual(report['target']['probe_url'], 'http://127.0.0.1:9090')
            self.assertEqual(opener.open.call_args.args[0].full_url, 'http://127.0.0.1:9090/healthz')
            self.assertEqual(next(case for case in report['results'] if case['check'] == 'http_probe')['status'], 'met')

    def test_config_rejection_requires_expected_diagnostic_not_a_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            context = Context(binary=pathlib.Path('/usr/bin/false'), evidence_dir=pathlib.Path(directory))
            with patch('conformance.checks.subprocess.run') as run:
                run.return_value.returncode = 1
                # Fixed process output is written to the real capture files by the dependency fake.
                def output(*args, **kwargs):
                    kwargs['stderr'].write(b'{"msg":"invalid configuration JSON: unknown field"}\n')
                    return run.return_value
                run.side_effect = output
                self.assertTrue(CHECKS['config_refuses_invalid'](context, {'fixture': 'unknown_field'}, {'exit_code': 1, 'diagnostic': 'unknown field'}).met)
                self.assertFalse(CHECKS['config_refuses_invalid'](context, {'fixture': 'unknown_field'}, {'exit_code': 1, 'diagnostic': 'different validation'}).met)
