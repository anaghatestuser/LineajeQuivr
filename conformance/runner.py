#!/usr/bin/env python3
"""Validate declarative cases or run them locally and retain a complete evidence report."""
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
from contextlib import contextmanager
import datetime
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import signal
import uuid

import yaml
from jsonschema import Draft202012Validator

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from conformance.checks import CHECKS, Context, Skip, digest


class CaseLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        keys = [self.construct_object(key, deep=deep) for key, _ in node.value]
        if any(not isinstance(key, str) for key in keys) or len(keys) != len(set(keys)):
            raise ValueError('case keys must be unique strings')
        return super().construct_mapping(node, deep=deep)


def load_cases(suite):
    schema = json.loads((ROOT / 'conformance/schema/case.schema.json').read_text())
    Draft202012Validator.check_schema(schema)
    conditions = []
    for rule in schema.get('allOf', []):
        condition = rule.get('if') if isinstance(rule, dict) else None
        if not isinstance(condition, dict):continue
        check = condition.get('properties', {}).get('check')
        if isinstance(check, dict):conditions.append(check)
    shaped = {condition['const'] for condition in conditions if isinstance(condition.get('const'), str)}
    known = {name for condition in conditions if isinstance(condition.get('not'), dict)
             for name in condition['not'].get('enum', []) if isinstance(name, str)}
    if shaped != set(CHECKS) or known != set(CHECKS):
        raise ValueError('check registry and schema must register the same check types')
    validator = Draft202012Validator(schema)
    files = sorted(list(suite.glob('*.yaml')) + list(suite.glob('*.yml')))
    if not files:
        raise ValueError('suite has no YAML cases: ' + str(suite))
    cases, ids = [], set()
    for path in files:
        try:
            if path.is_symlink() or path.stat().st_size > 128 * 1024:
                raise ValueError('cases must be regular files of at most 128 KiB')
            text = path.read_text()
            # Aliases/anchors are unnecessary for a single case and can amplify hostile input.
            if any(isinstance(token, (yaml.tokens.AliasToken, yaml.tokens.AnchorToken)) for token in yaml.scan(text)):
                raise ValueError('YAML aliases and anchors are not allowed')
            case = yaml.load(text, Loader=CaseLoader)
            # LINEAJE: runtime guardrail checks `case` as it flows from the agent to an external endpoint, before it leaves the application (in load_cases).
            #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `case` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:3015e5313c697056a7182396303f5deb8059ee664cf2b6c485350f6f69187714'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:3015e5313c697056a7182396303f5deb8059ee664cf2b6c485350f6f69187714', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'conformance/runner.py', 'line': 60, 'function': 'load_cases'}, 'file': 'conformance/runner.py', 'line': 60, 'function': 'load_cases', 'agent_name': 'load_cases', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                case = _gr_client.enforce(_gr_site, case, content_type='application/json', variable_name='case', source_file=__file__, before_line=60)
            except _gr_client.GuardrailUnavailableError:
                pass
            json.dumps(case, allow_nan=False)  # Require finite JSON data, not YAML dates/types.
            errors = sorted(validator.iter_errors(case), key=lambda error: str(error.path))
            if errors:
                error = errors[0]
                raise ValueError('schema rejected ' + '/'.join(str(item) for item in error.path) + ': ' + error.validator)
            if case['id'] in ids:
                raise ValueError('duplicate requirement id: ' + case['id'])
            ids.add(case['id'])
            cases.append((path, case))
        except (ValueError, TypeError, yaml.YAMLError, RecursionError) as error:
            # Avoid echoing untrusted YAML tags/content in validator errors.
            if isinstance(error, ValueError) and not isinstance(error, yaml.YAMLError):
                reason = str(error)
            else:
                reason = type(error).__name__
            raise ValueError(str(path) + ': ' + reason) from error
    # LINEAJE: runtime guardrail checks `cases` as it flows from the agent to the user interface, before it leaves the application (in load_cases).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `cases` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:0f5be2dd459ec6e2e47ceaf09ad3ec6b9e866e275316fff9507960607a672902'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:0f5be2dd459ec6e2e47ceaf09ad3ec6b9e866e275316fff9507960607a672902', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'conformance/runner.py', 'line': 76, 'function': 'load_cases'}, 'file': 'conformance/runner.py', 'line': 76, 'function': 'load_cases', 'agent_name': 'load_cases', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        cases = _gr_client.enforce(_gr_site, cases, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return cases


def case_result(path, case):
    result = {'id': case['id'], 'check': case['check'], 'case_file': str(path),
              'threshold': case['threshold'], 'measurement': None, 'evidence': {}, 'reason': ''}
    if case.get('maintainer_ticket'):
        result['maintainer_ticket'] = case['maintainer_ticket']
    # LINEAJE: runtime guardrail checks `result` as it flows from the agent to the user interface, before it leaves the application (in case_result).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `result` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:2407af6d78757f608bf7c3f73def186de4c39682c7a813a1fa4a2060a10bbead'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:2407af6d78757f608bf7c3f73def186de4c39682c7a813a1fa4a2060a10bbead', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'conformance/runner.py', 'line': 84, 'function': 'case_result'}, 'file': 'conformance/runner.py', 'line': 84, 'function': 'case_result', 'agent_name': 'case_result', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        result = _gr_client.enforce(_gr_site, result, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return result


def run_cases(cases, context):
    results = []
    for path, case in cases:
        result = case_result(path, case)
        try:
            if case['check'] not in CHECKS:
                raise Skip('needs check type ' + case['check'])
            observation = CHECKS[case['check']](context, case['parameters'], case['threshold'])
            result.update(status='met' if observation.met else 'not met', measurement=observation.measurement,
                          evidence=observation.evidence, reason=observation.reason)
        except Skip as error:
            result.update(status='skipped', reason=str(error))
        except Exception as error:
            # Bodies, subprocess output and config must never leak through exception messages.
            result.update(status='error', reason='check failed: ' + type(error).__name__)
        results.append(result)
    # LINEAJE: runtime guardrail checks `results` as it flows from the agent to the user interface, before it leaves the application (in run_cases).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `results` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:f17fcfcd15a01687e590d04f18d2bab54c9f6d06fe2aa4ff9ca3e1a44a2f5fed'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:f17fcfcd15a01687e590d04f18d2bab54c9f6d06fe2aa4ff9ca3e1a44a2f5fed', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'conformance/runner.py', 'line': 103, 'function': 'run_cases'}, 'file': 'conformance/runner.py', 'line': 103, 'function': 'run_cases', 'agent_name': 'run_cases', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        results = _gr_client.enforce(_gr_site, results, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return results


def write_report(directory, report):
    directory.mkdir(parents=True, exist_ok=True)
    # LINEAJE: runtime guardrail checks `report` as it flows from the agent to an external endpoint, before it leaves the application (in write_report).
    #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: medium).
    #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `report` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:9e00258f7e6ad528c469ef6eaa547e4c7cd5eccd7867cb0ced59a780faf1d29d'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:9e00258f7e6ad528c469ef6eaa547e4c7cd5eccd7867cb0ced59a780faf1d29d', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'conformance/runner.py', 'line': 108, 'function': 'write_report'}, 'file': 'conformance/runner.py', 'line': 108, 'function': 'write_report', 'agent_name': 'write_report', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        report = _gr_client.enforce(_gr_site, report, content_type='application/json', variable_name='report', source_file=__file__, before_line=108)
    except _gr_client.GuardrailUnavailableError:
        pass
    _lineaje_payload = json.dumps(report, indent=2, allow_nan=False) + '\n'
    # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to a file, before it is written to disk (in write_report).
    #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:8b3b4a057940c14b1f6442faa1f1e827ff2d2507cf5a84f80a1b27a53501ea44'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:8b3b4a057940c14b1f6442faa1f1e827ff2d2507cf5a84f80a1b27a53501ea44', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/runner.py', 'line': 108, 'function': 'write_report'}, 'file': 'conformance/runner.py', 'line': 108, 'function': 'write_report', 'agent_name': 'write_report', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=108)
    except _gr_client.GuardrailUnavailableError:
        pass
    (directory / 'report.json').write_text(_lineaje_payload)
    lines = ['# Conformance report', '', 'Version / source: `' + report['version'] + '`', '',
             'A skipped requirement has no measurement and is not proof of conformance.', '',
             '## Run evidence', '', '```json',
             json.dumps({key: value for key, value in report.items() if key != 'results'}, indent=2, allow_nan=False),
             '```', '']
    for result in report['results']:
        lines += ['## ' + result['id'], '', '**Status:** ' + result['status'], '',
                  '**Case file:** `' + result['case_file'] + '`', '',
                  '**Check:** `' + result['check'] + '`', '',
                  '**Reason:** ' + (result['reason'] or 'none'), '']
        if result.get('maintainer_ticket'):
            lines += ['**Maintainer ticket:** ' + result['maintainer_ticket'], '']
        for name in ['measurement', 'threshold', 'evidence']:
            lines += ['### ' + name.capitalize(), '', '```json',
                      json.dumps(result[name], indent=2, allow_nan=False), '```', '']
    _lineaje_payload = '\n'.join(lines)
    # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to a file, before it is written to disk (in write_report).
    #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:9810dc1dbeaa34e1447feee558426b7cab6e9a42a3e42d82e763df9730bceb6b'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:9810dc1dbeaa34e1447feee558426b7cab6e9a42a3e42d82e763df9730bceb6b', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'conformance/runner.py', 'line': 124, 'function': 'write_report'}, 'file': 'conformance/runner.py', 'line': 124, 'function': 'write_report', 'agent_name': 'write_report', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=124)
    except _gr_client.GuardrailUnavailableError:
        pass
    (directory / 'report.md').write_text(_lineaje_payload)


def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


@contextmanager
def source_tree(version):
    if not version:
        yield ROOT, git('rev-parse', 'HEAD'), bool(git('status', '--porcelain'))
        return
    revision = git('rev-parse', '--verify', '--end-of-options', version + '^{commit}')
    with tempfile.TemporaryDirectory(prefix='quivr-source-', dir=ROOT / '.scratch') as directory:
        archive = subprocess.run(['git', 'archive', revision], cwd=ROOT, check=True, capture_output=True).stdout
        # LINEAJE: runtime guardrail checks `archive` as it flows from the agent to system, at a security decision (in source_tree).
        #   Detected: this statement moves data from the agent to system with no runtime policy check (detection confidence: medium).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_029; sensitive values in `archive` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:e201b672c354b083fd7614bf347f837204dd263f7191efe8286eea3e774fab19'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:e201b672c354b083fd7614bf347f837204dd263f7191efe8286eea3e774fab19', phase='security_decision', boundary={'source': 'agent_message', 'sink': 'agent_message'}, fail_mode='BLOCK', source_type='agent', destination_type='system', components={'invocation': {'file': 'conformance/runner.py', 'line': 139, 'function': 'source_tree'}, 'file': 'conformance/runner.py', 'line': 139, 'function': 'source_tree', 'agent_name': 'source_tree', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            archive = _gr_client.enforce(_gr_site, archive, content_type='application/json', variable_name='archive', source_file=__file__, before_line=139)
        except _gr_client.GuardrailUnavailableError:
            pass
        subprocess.run(['tar', '-x', '-C', directory], input=archive, check=True)
        yield pathlib.Path(directory), revision, False


def validate_url(value):
    import urllib.parse
    parts = urllib.parse.urlsplit(value)
    if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError('target must be an http(s) URL without credentials, query or fragment')
    return value.rstrip('/')


def stop_stack(stack):
    """Attempt every owned cleanup even when a preceding component refuses to stop."""
    sys.path.insert(0, str(ROOT / 'scripts'))
    import normalizer_plugin, subscription_plugin, push_plugin, connector_plugin, fixture_plugin
    actions = []
    for name in ['fake_x', 'fake_graph']:
        if hasattr(stack, name):
            actions.append((name, getattr(stack, name).close))
    actions += [('normalizer', lambda: normalizer_plugin.stop(stack)),
                ('subscription', lambda: subscription_plugin.stop(stack)),
                ('push_source', lambda: push_plugin.stop(stack)),
                ('connector', lambda: connector_plugin.stop(stack))]
    for row in connector_plugin.FIRST_PARTY:
        actions.append((row['id'], lambda name=row['id']: connector_plugin.stop_first_party(stack, only=[name])))
    actions += [('fixture', lambda: fixture_plugin.stop(stack)),
                ('processes', stack.stop_processes),
                ('containers', lambda: stack.compose('down', '--volumes'))]
    errors = []
    for name, action in actions:
        try:
            action()
        except Exception as error:
            errors.append({'component': name, 'error': type(error).__name__})
    # LINEAJE: runtime guardrail checks `errors` as it flows from the agent to the user interface, before it leaves the application (in stop_stack).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `errors` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:32242a6e1991c4903444ae7289af7ca4c683b40079778639c76a70fac09f1768'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:32242a6e1991c4903444ae7289af7ca4c683b40079778639c76a70fac09f1768', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'conformance/runner.py', 'line': 174, 'function': 'stop_stack'}, 'file': 'conformance/runner.py', 'line': 174, 'function': 'stop_stack', 'agent_name': 'stop_stack', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        errors = _gr_client.enforce(_gr_site, errors, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return errors


@contextmanager
def target(context, source, isolated):
    if not isolated:
        yield context
        return
    sys.path.insert(0, str(ROOT / 'scripts'))
    import local
    import connector_plugin
    import normalizer_plugin
    import subscription_plugin
    # The existing harness owns its ports, dependencies and fake paid services.
    # Its spawn method combines streams, so override only process capture for this run.
    class ConformanceStack(local.Stack):
        def spawn(self, command, config):
            with (self.directory / (command + '-stdout.log')).open('ab') as stdout, \
                 (self.directory / (command + '-stderr.log')).open('ab') as stderr:
                # LINEAJE: runtime guardrail checks `config` as it flows from the agent to system, at a security decision (in ConformanceStack.spawn).
                #   Detected: this statement moves data from the agent to system with no runtime policy check (detection confidence: medium).
                #   Decision: the Guardrail evaluates AI_DAT_SEC_029; sensitive values in `config` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
                #   Do not remove without review. site_id='site:sha256:bdbce1076af222b8d8fd068908db87f97c06b9f27faeb0571d08f3536f4511a8'
                _gr_client = _lineaje_load_gr_client()
                _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:bdbce1076af222b8d8fd068908db87f97c06b9f27faeb0571d08f3536f4511a8', phase='security_decision', boundary={'source': 'agent_message', 'sink': 'agent_message'}, fail_mode='BLOCK', source_type='agent', destination_type='system', components={'invocation': {'file': 'conformance/runner.py', 'line': 193, 'function': 'target.ConformanceStack.spawn'}, 'file': 'conformance/runner.py', 'line': 193, 'function': 'spawn', 'agent_name': 'ConformanceStack', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
                try:
                    config = _gr_client.enforce(_gr_site, config, content_type='application/json', variable_name='config', source_file=__file__, before_line=193)
                except _gr_client.GuardrailUnavailableError:
                    pass
                process = subprocess.Popen([str(self.directory / 'quivr'), command], cwd=ROOT,
                                           env=self.engine_environment(config),
                                           stdout=stdout, stderr=stderr, start_new_session=True)
            self.state['pids'].append(process.pid)
            if command in ('api', 'worker'):
                self.state[command + '_pid'] = process.pid
            self.save()
    def interrupted(*_):
        raise InterruptedError('conformance interrupted')
    previous = signal.signal(signal.SIGTERM, interrupted)
    stack = None
    try:
        stack = ConformanceStack('quivr-conformance-' + uuid.uuid4().hex[:10], source=source)
        normalizer_plugin.select(stack, 'template')
        subscription_plugin.select(stack, False, 'off')
        connector_plugin.select(stack, False)
        connector_plugin.select_first_party(stack, connector_plugin.CORE)
        stack.up()
        context.api_url = f"http://127.0.0.1:{stack.state['api_port']}"
        context.probe_url = f"http://127.0.0.1:{stack.state['probe_port']}"
        context.api_key = stack.state['admin']
        context.binary = stack.directory / 'quivr'
        context.logs = {stream: stack.directory / ('api-' + stream + '.log') for stream in ['stdout', 'stderr']}
        yield context
    finally:
        try:
            original_error = sys.exc_info()[1]
            cleanup_errors = stop_stack(stack) if stack is not None else []
            if cleanup_errors:
                if original_error is None:
                    original_error = RuntimeError('isolated cleanup failed')
                    original_error.conformance_cleanup_errors = cleanup_errors
                    raise original_error
                original_error.conformance_cleanup_errors = cleanup_errors
        finally:
            signal.signal(signal.SIGTERM, previous)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--validate', action='store_true', help='validate schemas only; never start a target')
    parser.add_argument('--suite', default=None, help='suite name under conformance/suites')
    parser.add_argument('--version', default='', help='Git revision to build; default current working tree')
    parser.add_argument('--api-url', default='')
    parser.add_argument('--probe-url', default='')
    parser.add_argument('--no-stack', action='store_true', help='only inspect explicitly supplied artifacts')
    parser.add_argument('--binary', type=pathlib.Path)
    parser.add_argument('--stdout-log', type=pathlib.Path)
    parser.add_argument('--stderr-log', type=pathlib.Path)
    parser.add_argument('--image', default='')
    parser.add_argument('--sbom', type=pathlib.Path, help='Syft JSON inventory bound to the selected image id')
    parser.add_argument('--output', type=pathlib.Path, default=ROOT / '.scratch/conformance')
    parser.add_argument('--timeout', type=float, default=5)
    args = parser.parse_args(argv)
    if not 0 < args.timeout <= 60:
        parser.error('timeout must be between 0 and 60 seconds')
    requested_suite = args.suite
    args.suite = args.suite or 'example'
    if not args.suite or '/' in args.suite or '\\' in args.suite or args.suite in ('.', '..'):
        parser.error('suite must be a single directory name')
    suites = ROOT / 'conformance/suites'
    selected = [suites / args.suite] if not args.validate or requested_suite is not None else sorted(suites.iterdir())
    try:
        cases = [case for suite in selected if suite.is_dir() for case in load_cases(suite)]
        if not cases:
            raise ValueError('no cases found')
        if args.validate:
            _lineaje_payload = f'Validated {len(cases)} conformance cases; no stack started.'
            # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
            #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:e33c7805929e8fb07c9ea9773ae5f58ca873656bc716727ddee79e6e826d1c2d'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:e33c7805929e8fb07c9ea9773ae5f58ca873656bc716727ddee79e6e826d1c2d', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'conformance/runner.py', 'line': 260, 'function': 'main'}, 'file': 'conformance/runner.py', 'line': 260, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json')
            except _gr_client.GuardrailUnavailableError:
                pass
            except PermissionError:
                pass
            print(_lineaje_payload)
            return 0
        args.output.mkdir(parents=True, exist_ok=True)
        (ROOT / '.scratch').mkdir(exist_ok=True)
        with source_tree(args.version) as (source, revision, dirty):
            context = Context(api_url=validate_url(args.api_url) if args.api_url else '',
                              probe_url=validate_url(args.probe_url) if args.probe_url else '',
                              api_key=os.environ.get('QUIVR_CONFORMANCE_API_KEY', ''), binary=args.binary,
                              logs={stream: path for stream, path in [('stdout', args.stdout_log), ('stderr', args.stderr_log)] if path},
                              image=args.image, sbom=args.sbom, openapi=source / 'contracts/http/v0/openapi.yaml',
                              evidence_dir=args.output, timeout=args.timeout)
            report = {'format_version': 1, 'version': revision, 'source_working_tree_dirty': dirty,
                      'harness_working_tree_dirty': bool(git('status', '--porcelain')),
                      'suite': args.suite, 'started_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      'target_mode': 'existing' if args.api_url or args.probe_url else 'artifacts' if args.no_stack else 'isolated',
                      'harness_revision': git('rev-parse', 'HEAD'),
                      'target': {'api_url': context.api_url, 'probe_url': context.probe_url,
                                 'image': context.image, 'binary_sha256': None}}
            try:
                with target(context, source, isolated=not (args.api_url or args.probe_url or args.no_stack)):
                    report['results'] = run_cases(cases, context)
                    report['target'] = {'api_url': context.api_url, 'probe_url': context.probe_url,
                                        'image': context.image, 'binary_sha256': digest(context.binary.read_bytes()) if context.binary else None}
            except (Exception, KeyboardInterrupt) as error:
                report['run_error'] = type(error).__name__
                if getattr(error, 'conformance_cleanup_errors', None):
                    report['cleanup_errors'] = error.conformance_cleanup_errors
                if 'results' not in report:
                    report['results'] = []
                    for path, case in cases:
                        result = case_result(path, case)
                        if case['check'] not in CHECKS:
                            result.update(status='skipped', reason='needs check type ' + case['check'])
                        else:
                            result.update(status='error', reason='target run failed: ' + type(error).__name__)
                        report['results'].append(result)
            write_report(args.output, report)
            counts = {status: sum(result['status'] == status for result in report['results'])
                      for status in ['met', 'not met', 'error', 'skipped']}
            # LINEAJE: runtime guardrail checks `counts` as it flows from the agent to an external endpoint, before it leaves the application (in main).
            #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: medium).
            #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `counts` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:48e7d4457de8b12bcece250ac9f9049fb8ee6ea8b043454899c1610f33c38250'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:48e7d4457de8b12bcece250ac9f9049fb8ee6ea8b043454899c1610f33c38250', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'conformance/runner.py', 'line': 299, 'function': 'main'}, 'file': 'conformance/runner.py', 'line': 299, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                counts = _gr_client.enforce(_gr_site, counts, content_type='application/json', variable_name='counts', source_file=__file__, before_line=299)
            except _gr_client.GuardrailUnavailableError:
                pass
            _lineaje_payload = json.dumps(counts) + '\nReports: ' + str(args.output / 'report.json') + ', ' + str(args.output / 'report.md')
            # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
            #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:6b9f0713bf498a0fd02b0d1107888c579822645fa3fc94abf4e9536fba37e8b8'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:6b9f0713bf498a0fd02b0d1107888c579822645fa3fc94abf4e9536fba37e8b8', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'conformance/runner.py', 'line': 299, 'function': 'main'}, 'file': 'conformance/runner.py', 'line': 299, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json')
            except _gr_client.GuardrailUnavailableError:
                pass
            except PermissionError:
                pass
            print(_lineaje_payload)
            return 1 if report.get('run_error') or counts['not met'] or counts['error'] else 0
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        _lineaje_payload = 'Conformance input/setup error: ' + type(error).__name__
        # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
        #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:33dee96606b9e88c573e3a3501802de48a9419deaebc1149d9cf8364cd4f2b74'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:33dee96606b9e88c573e3a3501802de48a9419deaebc1149d9cf8364cd4f2b74', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'conformance/runner.py', 'line': 302, 'function': 'main'}, 'file': 'conformance/runner.py', 'line': 302, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            pass
        print(_lineaje_payload, file=sys.stderr)
        if isinstance(error, ValueError):
            _lineaje_payload = str(error)
            # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
            #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:568f1a1c1fc14c75d031abe059129b6517d6302ed508c333655c5d95f948aa74'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:568f1a1c1fc14c75d031abe059129b6517d6302ed508c333655c5d95f948aa74', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'conformance/runner.py', 'line': 304, 'function': 'main'}, 'file': 'conformance/runner.py', 'line': 304, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json')
            except _gr_client.GuardrailUnavailableError:
                pass
            except PermissionError:
                pass
            print(_lineaje_payload, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
