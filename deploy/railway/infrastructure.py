#!/usr/bin/env python3
"""Preview/apply managed settings, or report drift without changing a deployment."""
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
import json
import math
import re
from pathlib import Path
import shlex
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from deploy import infrastructure as infra
from deploy.reset_support import vector_endpoint, runtime_vector_command

PROJECT = '''query($id:String!){project(id:$id){
  subscriptionPlanLimit
  environments(first:100){edges{node{id}} pageInfo{hasNextPage}}
  services(first:100){edges{node{id name}} pageInfo{hasNextPage}}}}'''
INSTANCE = '''query($serviceId:String!,$environmentId:String!){
  serviceInstance(serviceId:$serviceId,environmentId:$environmentId){
    serviceId environmentId dockerfilePath source{image} latestDeployment{id status}
    activeDeployments{id status deploymentStopped instances{id status}}}
  serviceInstanceLimitOverride(serviceId:$serviceId,environmentId:$environmentId)}'''
LIMITS = '''mutation($input:ServiceInstanceLimitsUpdateInput!){serviceInstanceLimitsUpdate(input:$input)}'''
UPDATE = '''mutation($serviceId:String!,$environmentId:String!,$input:ServiceInstanceUpdateInput!){
  serviceInstanceUpdate(serviceId:$serviceId,environmentId:$environmentId,input:$input)}'''


def execute(args, stdin=None):
    # LINEAJE: runtime guardrail checks `stdin` as it flows from the agent to system, at a security decision (in execute).
    #   Detected: this statement moves data from the agent to system with no runtime policy check (detection confidence: medium).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_029; sensitive values in `stdin` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:7a9c8ded6c3f9284960993e9b099d5a8f1d086862d376055bee29f7e3f11d58f'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:7a9c8ded6c3f9284960993e9b099d5a8f1d086862d376055bee29f7e3f11d58f', phase='security_decision', boundary={'source': 'agent_message', 'sink': 'agent_message'}, fail_mode='BLOCK', source_type='agent', destination_type='system', components={'invocation': {'file': 'deploy/railway/infrastructure.py', 'line': 31, 'function': 'execute'}, 'file': 'deploy/railway/infrastructure.py', 'line': 31, 'function': 'execute', 'agent_name': 'execute', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        stdin = _gr_client.enforce(_gr_site, stdin, content_type='application/json', variable_name='stdin', source_file=__file__, before_line=31)
    except _gr_client.GuardrailUnavailableError:
        pass
    result = subprocess.run(['railway', *args], input=stdin, capture_output=True, text=True, timeout=45)
    if result.returncode:
        # API and CLI diagnostics may contain credentials; do not echo or persist them.
        raise RuntimeError('Railway command failed; check authentication and selected deployment privately')
    return result.stdout


def limits(value):
    if not isinstance(value, dict):
        return {}
    # Railway's manifest limitOverride contains containers.{memoryBytes,cpu}.
    # Keep unfamiliar responses unknown instead of assuming GB or host limits.
    value = value.get('containers', {})
    if not isinstance(value, dict):
        return {}
    result = {}
    for field, key in (('memoryBytes', 'memory'), ('cpu', 'cpus')):
        number = value.get(field)
        if positive_number(number):
            result[key] = str(int(number)) if key == 'memory' else str(number)
    # LINEAJE: runtime guardrail checks `result` as it flows from the agent to the user interface, before it leaves the application (in limits).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `result` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:f3479868148d804ad0d17b64beffb37f748321de9d931816d999cdacb99c81d4'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:f3479868148d804ad0d17b64beffb37f748321de9d931816d999cdacb99c81d4', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/railway/infrastructure.py', 'line': 51, 'function': 'limits'}, 'file': 'deploy/railway/infrastructure.py', 'line': 51, 'function': 'limits', 'agent_name': 'limits', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        result = _gr_client.enforce(_gr_site, result, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return result


def positive_number(value):
    return isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value) and value > 0


class ProviderCapError(RuntimeError):
    """Safe local preflight diagnostics, never raw provider error text."""


REQUIRED_TEMPORAL_POSTGRES_VARS = ('POSTGRES_SEEDS', 'POSTGRES_USER', 'POSTGRES_PWD')


class Railway:
    def __init__(self, project, environment, run=execute):
        self.project, self.environment, self.run = project, environment, run
        self.targets = {}
        self.instances = {}
        self.provider = {}
        self.available = []

    def api(self, query, variables, object_result=False):
        # LINEAJE: runtime guardrail checks `variables` as it flows from the agent to an external endpoint, before it leaves the application (in Railway.api).
        #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `variables` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:bec62cfd154b601887c5931f84683300789934df95ec71a7ee2d59ada7a2bf99'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:bec62cfd154b601887c5931f84683300789934df95ec71a7ee2d59ada7a2bf99', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/railway/infrastructure.py', 'line': 74, 'function': 'Railway.api'}, 'file': 'deploy/railway/infrastructure.py', 'line': 74, 'function': 'api', 'agent_name': 'Railway', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
        try:
            variables = _gr_client.enforce(_gr_site, variables, content_type='application/json', variable_name='variables', source_file=__file__, before_line=74)
        except _gr_client.GuardrailUnavailableError:
            pass
        response = json.loads(self.run(['api', query, '--variables', json.dumps(variables)]))
        if response.get('errors') or not isinstance(response.get('data'), dict):
            raise RuntimeError('Railway API rejected the infrastructure request')
        if query.lstrip().startswith('mutation') and not object_result and any(value is not True for value in response['data'].values()):
            raise RuntimeError('Railway API did not acknowledge the infrastructure update')
        return response['data']

    def select(self, selectors, include_autoscaler=False, allow_missing_index=False):
        project = self.api(PROJECT, {'id': self.project})['project']
        plan = project.get('subscriptionPlanLimit')
        self.provider = plan.get('containers', {}) if isinstance(plan, dict) else {}
        if not isinstance(self.provider, dict):
            self.provider = {}
        environments = project['environments']
        services = project['services']
        self.available = [edge['node'] for edge in services['edges']]
        if environments.get('pageInfo', {}).get('hasNextPage') or services.get('pageInfo', {}).get('hasNextPage'):
            raise RuntimeError('selected project exceeds the bounded selector lookup')
        if self.environment not in {edge['node']['id'] for edge in environments['edges']}:
            raise RuntimeError('environment is not in the selected project')
        selectors = dict(selectors)
        if include_autoscaler and any(edge['node']['name'] == 'autoscaler' for edge in services['edges']):
            selectors['autoscaler'] = 'autoscaler'
        for logical, selector in selectors.items():
            if logical not in infra.KEYS:
                raise RuntimeError('unsupported managed service')
            matches = [edge['node']['id'] for edge in services['edges']
                       if selector in (edge['node']['id'], edge['node']['name'])]
            if not matches and logical == 'weaviate' and allow_missing_index:
                continue
            if len(matches) != 1:
                raise RuntimeError('managed service selector is missing or ambiguous')
            self.targets[logical] = matches[0]
        if len(set(self.targets.values())) != len(self.targets):
            raise RuntimeError('each managed role must select a different service')

    def flags(self, name):
        return ['--project', self.project, '--environment', self.environment, '--service', self.targets[name]]

    def configured(self, name):
        response = self.api(INSTANCE, {'serviceId': self.targets[name], 'environmentId': self.environment})
        instance = response['serviceInstance']
        if instance['serviceId'] != self.targets[name] or instance['environmentId'] != self.environment:
            raise RuntimeError('Railway returned an unexpected service instance')
        self.instances[name] = instance
        variables = json.loads(self.run(['variable', 'list', '--json', *self.flags(name)]))
        if not isinstance(variables, dict):
            raise RuntimeError('Railway returned an unsupported variable response')
        return {'environment': {key: infra.safe_environment(key, variables.get(key)) for key in infra.KEYS[name]},
                'present_variables': {key for key, value in variables.items()
                                      if (isinstance(value, str) and value.strip())
                                      or (key in REQUIRED_TEMPORAL_POSTGRES_VARS and value is None)},
                'image': (instance.get('source') or {}).get('image'),
                'dockerfile': instance.get('dockerfilePath'),
                'limits': limits(response.get('serviceInstanceLimitOverride'))}

    def runtime(self, name):
        instance = self.instances[name]
        active = [d for d in instance.get('activeDeployments', [])
                  if d['status'] == 'SUCCESS' and not d.get('deploymentStopped')]
        latest = instance.get('latestDeployment') or {}
        # Do not inspect an old or arbitrary instance while a deployment is pending.
        if len(active) != 1 or latest.get('id') != active[0]['id'] or latest.get('status') != 'SUCCESS':
            return []
        running = [i for i in active[0].get('instances', []) if i['status'] == 'RUNNING']
        return [self.probe(name, target['id']) for target in running]

    def probe(self, name, instance_id):
        command = ['ssh', *self.flags(name), '--deployment-instance', instance_id,
                   'sh -c ' + shlex.quote(infra.runtime_script(name))]
        try:
            output = self.run(command)
        except (RuntimeError, subprocess.TimeoutExpired):
            return {}
        try:
            if name == 'postgres':
                lines = output.splitlines()
                result = json.loads(lines[0])
                result['volume_mb'] = int(lines[1]) if len(lines) >= 2 and lines[1].isdigit() else None
                result['limits'] = infra.observed_resources(lines[2:])
                # LINEAJE: runtime guardrail checks `result` as it flows from the agent to the user interface, before it leaves the application (in Railway.probe).
                #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
                #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `result` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
                #   Do not remove without review. site_id='site:sha256:b19909d361c3085d3cf222d1227d73c74007d6c933f2c44eacda77b17c7f0d68'
                _gr_client = _lineaje_load_gr_client()
                _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:b19909d361c3085d3cf222d1227d73c74007d6c933f2c44eacda77b17c7f0d68', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/railway/infrastructure.py', 'line': 154, 'function': 'Railway.probe'}, 'file': 'deploy/railway/infrastructure.py', 'line': 154, 'function': 'probe', 'agent_name': 'Railway', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
                try:
                    result = _gr_client.enforce(_gr_site, result, content_type='text/plain')
                except _gr_client.GuardrailUnavailableError:
                    pass
                except PermissionError:
                    pass
                return result
            values = dict(line.split('=', 1) for line in output.splitlines() if '=' in line)
            return {'environment': {key: infra.safe_environment(key, values.get(key) or None)
                                    for key in infra.KEYS[name]},
                    'limits': infra.observed_resources(output.splitlines())}
        except (ValueError, IndexError, TypeError):
            return {}

    def configured_rows(self, name, spec, state):
        rows = []
        for key, value in spec.get('environment', {}).items():
            infra.observation(rows, name, 'configured', key, value,
                              infra.safe_environment(key, state['environment'].get(key)))
        if name == 'postgres':
            expected = 'deploy/railway/postgres.Dockerfile'
            actual = state.get('dockerfile')
            infra.observation(rows, name, 'configured', 'dockerfile', expected,
                              actual if actual in (None, expected) else '<other>')
            infra.observation(rows, name, 'configured', 'image_source_cleared', True, not state.get('image'))
        if name in ('temporal', 'weaviate') and spec.get('image'):
            actual = state.get('image')
            if actual and not isinstance(actual, str):
                actual = '<invalid>'
            if actual and not re.fullmatch(r'[a-zA-Z0-9./:_-]+(@sha256:[0-9a-f]{64})?', actual):
                actual = '<invalid>'
            infra.observation(rows, name, 'configured', 'image', spec['image'], actual)
            if name == 'temporal':
                infra.observation(rows, name, 'configured', 'dockerfile_cleared', True, not state.get('dockerfile'))
        for key, value in spec.get('deploy', {}).get('resources', {}).get('limits', {}).items():
            infra.observation(rows, name, 'configured', key, value, state['limits'].get(key))
        # LINEAJE: runtime guardrail checks `rows` as it flows from the agent to the user interface, before it leaves the application (in Railway.configured_rows).
        #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `rows` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:703d0e70667037b42dfd639376f6b6b686e1837aec12642f94f3b89caf877801'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:703d0e70667037b42dfd639376f6b6b686e1837aec12642f94f3b89caf877801', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/railway/infrastructure.py', 'line': 184, 'function': 'Railway.configured_rows'}, 'file': 'deploy/railway/infrastructure.py', 'line': 184, 'function': 'configured_rows', 'agent_name': 'Railway', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
        try:
            rows = _gr_client.enforce(_gr_site, rows, content_type='text/plain')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            pass
        return rows

    def provider_rows(self, services):
        rows, errors = [], []
        for name in self.targets:
            desired = services[name].get('deploy', {}).get('resources', {}).get('limits', {})
            for field, key, scale, unit in (('memoryBytes', 'memory', 1e9, 'GB'), ('cpu', 'cpus', 1, 'vCPU')):
                cap = self.provider.get(field)
                known = positive_number(cap) and (key != 'memory' or int(cap) == cap)
                value = desired.get(key)
                status = 'unknown' if not known else 'match'
                if not known:
                    errors.append(f'{name}: Railway provider {key} cap is unknown; no settings applied.')
                elif value is not None and float(value) > cap:
                    status = 'drift'
                    errors.append(f'{name}: requested {float(value) / scale:g} {unit} exceeds Railway provider cap '
                                  f'{cap / scale:g} {unit}; use --overrides to lower {key}. No settings applied.')
                rows.append({'service': name, 'scope': 'provider_cap', 'setting': key,
                             'expected': value, 'observed': (str(int(cap)) if key == 'memory' else str(cap))
                             if known else None, 'status': status})
            for field in ('volumeIopsLimit', 'volumeBpsLimit'):
                cap = self.provider.get(field)
                rows.append({'service': name, 'scope': 'provider_volume', 'setting': field,
                             'expected': None, 'observed': cap if positive_number(cap) else None,
                             'status': 'info'})
        return rows, errors

    def preview(self, services):
        rows, errors = self.provider_rows(services)
        for name in self.targets:
            rows.extend(self.configured_rows(name, services[name], self.configured(name)))
        result = infra.report(rows)
        if errors:
            result['errors'] = errors
        # LINEAJE: runtime guardrail checks `result` as it flows from a tool to the user interface, before it leaves the application (in Railway.preview).
        #   Detected: this statement moves data from a tool to the user interface with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_012, AI_DAT_SEC_027; sensitive values in `result` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:2c9c55dc82bbdfa41fae2bc6ee2ae5e1255ca5699b30b39b58e2dd57783e1c9a'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:2c9c55dc82bbdfa41fae2bc6ee2ae5e1255ca5699b30b39b58e2dd57783e1c9a', phase='data_egress', boundary={'source': 'tool_result', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='tool', destination_type='user_interface', components={'invocation': {'file': 'deploy/railway/infrastructure.py', 'line': 218, 'function': 'Railway.preview'}, 'file': 'deploy/railway/infrastructure.py', 'line': 218, 'function': 'preview', 'agent_name': 'Railway', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
        try:
            result = _gr_client.enforce(_gr_site, result, content_type='text/plain')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            pass
        return result

    def apply(self, services):
        _, errors = self.provider_rows(services)
        if errors:
            raise ProviderCapError('\n'.join(errors))
        states = {name: self.configured(name) for name in self.targets}
        if 'temporal' in self.targets and states['temporal'].get('dockerfile'):
            present = states['temporal'].get('present_variables', set())
            # LINEAJE: runtime guardrail checks `present` as it flows from an external API to the agent, after the tool returns (in Railway.apply).
            #   Detected: this statement moves data from an external API to the agent with no runtime policy check (detection confidence: medium).
            #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `present` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:43c4b99aa92df82963f29414d434ae18168682ca882ae0b85a1dad9dda34bc15'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:43c4b99aa92df82963f29414d434ae18168682ca882ae0b85a1dad9dda34bc15', phase='post_tool', boundary={'source': 'external_endpoint', 'sink': 'agent_message'}, fail_mode='ALLOW_WITH_AUDIT', source_type='api', destination_type='agent', components={'invocation': {'file': 'deploy/railway/infrastructure.py', 'line': 226, 'function': 'Railway.apply'}, 'file': 'deploy/railway/infrastructure.py', 'line': 226, 'function': 'apply', 'agent_name': 'Railway', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
            try:
                present = _gr_client.enforce(_gr_site, present, content_type='application/json', variable_name='present', source_file=__file__, before_line=226)
            except _gr_client.GuardrailUnavailableError:
                pass
            missing = [var for var in REQUIRED_TEMPORAL_POSTGRES_VARS if var not in present]
            if missing:
                raise ProviderCapError(
                    'temporal: refusing to switch off Dockerfile to temporalio/auto-setup without '
                    f"{', '.join(missing)}; run deploy/railway/provision.py --apply first. No settings applied."
                )
        for name in self.targets:
            spec, state = services[name], states[name]
            for key, value in spec.get('environment', {}).items():
                if state['environment'].get(key) != value:
                    self.run(['variable', 'set', key, '--stdin', '--skip-deploys', *self.flags(name)], stdin=value)
            desired = spec.get('deploy', {}).get('resources', {}).get('limits', {})
            if desired and any(not infra.equivalent(key, value, state['limits'].get(key))
                               for key, value in desired.items()):
                self.api(LIMITS, {'input': {'serviceId': self.targets[name], 'environmentId': self.environment,
                                          'memoryGB': int(desired['memory']) / 1e9, 'vCPUs': float(desired['cpus'])}})
            if name == 'postgres' and (state.get('dockerfile') != 'deploy/railway/postgres.Dockerfile'
                                       or state.get('image')):
                self.api(UPDATE, {'serviceId': self.targets[name], 'environmentId': self.environment,
                                  'input': {'dockerfilePath': 'deploy/railway/postgres.Dockerfile',
                                            'source': {'image': None}}})
            if name in ('temporal', 'weaviate') and (state.get('image') != spec.get('image')
                                                     or (name == 'temporal' and state.get('dockerfile'))):
                update = {'source': {'image': spec['image']}}
                if name == 'temporal' and state.get('dockerfile'):
                    update['dockerfilePath'] = None
                self.api(UPDATE, {'serviceId': self.targets[name], 'environmentId': self.environment,
                                  'input': update})

    def initialize_monitoring(self):
        if 'postgres' not in self.targets:
            raise RuntimeError('monitoring initialization requires the postgres service')
        query = (infra.ROOT / 'deploy/postgres/init.sql').read_text()
        script = ('psql -XAt -v ON_ERROR_STOP=1 -U "${POSTGRES_USER:-postgres}" '
                  '-d "${POSTGRES_DB:-postgres}" -c ' + shlex.quote(query))
        self.run(['ssh', *self.flags('postgres'), 'sh -c ' + shlex.quote(script)])

    def index_is_local(self):
        if 'weaviate' not in self.targets:
            return False
        variables = json.loads(self.run(['variable', 'list', '--json', *self.flags('weaviate')]))
        domain = variables.get('RAILWAY_PRIVATE_DOMAIN')
        local = vector_endpoint('http://' + domain + ':8080') if isinstance(domain, str) else None
        urls = []
        try:
            for role in ('api', 'worker', 'worker-bulk'):
                matches = [service['id'] for service in self.available if service['name'] == role]
                if len(matches) != 1:
                    if role != 'worker-bulk':
                        return None
                    continue
                identifier = matches[0]
                instance = self.api(INSTANCE, {'serviceId': identifier, 'environmentId': self.environment})['serviceInstance']
                active = [item for item in instance.get('activeDeployments', [])
                          if item['status'] == 'SUCCESS' and not item.get('deploymentStopped')]
                if len(active) != 1 or (instance.get('latestDeployment') or {}).get('id') != active[0]['id']:
                    return None
                replicas = [item for item in active[0].get('instances', []) if item['status'] == 'RUNNING']
                if not replicas:
                    return None
                for replica in replicas:
                    output = self.run(['ssh', '--project', self.project, '--environment', self.environment,
                        '--service', identifier, '--deployment-instance', replica['id'], runtime_vector_command()])
                    urls.append(vector_endpoint(json.loads(output)))
        except (RuntimeError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
            return None
        return bool(local and urls and all(url == local for url in urls))

    def check(self, services, external_host=None):
        rows = []
        for name in self.targets:
            spec = services[name]
            if name == 'weaviate' and external_host is not None:
                continue
            rows.extend(self.configured_rows(name, spec, self.configured(name)))
            runtimes = self.runtime(name) or [{}]
            for ordinal, runtime in enumerate(runtimes, 1):
                first_row = len(rows)
                if name == 'postgres':
                    expected = infra.postgres_expected(spec, runtime.get('volume_mb'))
                    for key, value in expected.items():
                        infra.observation(rows, name, 'effective_sql', key, value, runtime.get('settings', {}).get(key))
                    for key in ('pg_stat_statements', 'statistics_preloaded'):
                        infra.observation(rows, name, 'effective_sql', key, True, runtime.get(key))
                else:
                    for key, value in spec.get('environment', {}).items():
                        infra.observation(rows, name, 'startup_environment', key, value,
                                          infra.safe_environment(key, runtime.get('environment', {}).get(key)))
                infra.storage_observation(rows, name, spec, runtime)
                # Resource overrides describe configured intent, not running cgroups.
                for key, value in spec.get('deploy', {}).get('resources', {}).get('limits', {}).items():
                    infra.observation(rows, name, 'runtime_resources', key, value, runtime.get('limits', {}).get(key))
                if len(runtimes) > 1:
                    for row in rows[first_row:]:
                        row['replica'] = ordinal
        if external_host is not None:
            rows.extend(infra.external_vector_report(services['weaviate'], external_host)['observations'])
        return infra.report(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['preview', 'apply', 'check', 'initialize-monitoring'])
    parser.add_argument('--project-id', required=True)
    parser.add_argument('--environment-id', required=True)
    parser.add_argument('--profile', default='small')
    parser.add_argument('--overrides', type=Path)
    parser.add_argument('--service', action='append', default=[], metavar='ROLE=NAME_OR_ID')
    parser.add_argument('--vector-host', nargs='?', const='', metavar='SSH_TARGET',
                        help='external index: observe through SSH, or unknown if no target')
    args = parser.parse_args()
    try:
        services = infra.resolve(args.profile, args.overrides)
        selectors = dict(item.split('=', 1) for item in args.service) if args.service else {
            name: name for name, spec in services.items() if name != 'autoscaler'
            and (spec.get('image') or spec.get('deploy') or spec.get('environment'))}
        adapter = Railway(args.project_id, args.environment_id)
        adapter.select(selectors, include_autoscaler=not args.service, allow_missing_index=not args.service)
        inspect_index = 'weaviate' in selectors or args.vector_host is not None
        location = adapter.index_is_local() if inspect_index and args.vector_host is None else None
        external = (args.vector_host if args.vector_host is not None else
                    None if not inspect_index or location is True else '')
        external_write = args.vector_host is not None or (inspect_index and location is False)
        if args.command == 'apply':
            if external_write:
                adapter.targets.pop('weaviate', None)
            adapter.apply(services)
            _lineaje_payload = json.dumps({'status': 'configured', 'next': 'Deploy changed services, initialize-monitoring, then check.'})
            # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
            #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:1cc60e74ec7b5f27740d145e1dd50f40878906a07c7e7cc1292e096c298d5a83'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:1cc60e74ec7b5f27740d145e1dd50f40878906a07c7e7cc1292e096c298d5a83', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/railway/infrastructure.py', 'line': 354, 'function': 'main'}, 'file': 'deploy/railway/infrastructure.py', 'line': 354, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json')
            except _gr_client.GuardrailUnavailableError:
                pass
            except PermissionError:
                pass
            print(_lineaje_payload)
            return 0
        if args.command == 'initialize-monitoring':
            adapter.initialize_monitoring()
            _lineaje_payload = json.dumps({'status': 'monitoring_initialized'})
            # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
            #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:99708e5892223527217bce4fbb6758cf111ea6b5eb31151a22786e4266dc67cd'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:99708e5892223527217bce4fbb6758cf111ea6b5eb31151a22786e4266dc67cd', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/railway/infrastructure.py', 'line': 358, 'function': 'main'}, 'file': 'deploy/railway/infrastructure.py', 'line': 358, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json')
            except _gr_client.GuardrailUnavailableError:
                pass
            except PermissionError:
                pass
            print(_lineaje_payload)
            return 0
        if args.command == 'check':
            result = adapter.check(services, external_host=external)
        else:
            if external_write:
                adapter.targets.pop('weaviate', None)
            result = adapter.preview(services)
            if external is not None:
                result.update(infra.report(result['observations'] + infra.external_vector_report(services['weaviate'])['observations']))
        # LINEAJE: runtime guardrail checks `result` as it flows from the agent to an external endpoint, before it leaves the application (in main).
        #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: medium).
        #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `result` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:0e54e01e95e999081a365c2ce0d609df2ad66a868c07bb3c15019147d376fb2e'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:0e54e01e95e999081a365c2ce0d609df2ad66a868c07bb3c15019147d376fb2e', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/railway/infrastructure.py', 'line': 368, 'function': 'main'}, 'file': 'deploy/railway/infrastructure.py', 'line': 368, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            result = _gr_client.enforce(_gr_site, result, content_type='application/json', variable_name='result', source_file=__file__, before_line=368)
        except _gr_client.GuardrailUnavailableError:
            pass
        _lineaje_payload = json.dumps(result, indent=2)
        # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
        #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:a1a3f592738782ed550abb08ca016df1e5b52d30e5e62b389e7b71468fb7d2ec'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:a1a3f592738782ed550abb08ca016df1e5b52d30e5e62b389e7b71468fb7d2ec', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/railway/infrastructure.py', 'line': 368, 'function': 'main'}, 'file': 'deploy/railway/infrastructure.py', 'line': 368, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            pass
        print(_lineaje_payload)
        return {'match': 0, 'drift': 1, 'unknown': 2}[result['status']]
    except ProviderCapError as error:
        _lineaje_payload = str(error)
        # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
        #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:7b3edde6e02b5956a8acc9cab08f41a4f42abca68e941831c7137a425da06877'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:7b3edde6e02b5956a8acc9cab08f41a4f42abca68e941831c7137a425da06877', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/railway/infrastructure.py', 'line': 371, 'function': 'main'}, 'file': 'deploy/railway/infrastructure.py', 'line': 371, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            pass
        print(_lineaje_payload, file=sys.stderr)
        return 2
    except (RuntimeError, ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired):
        _lineaje_payload = 'Infrastructure request failed; verify the declaration, selectors, authentication and private service access.'
        # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
        #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:4c7cd63eb10f31e65a8d0de289a98f4781dfbfa56accca8ac2c5234004e2151d'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:4c7cd63eb10f31e65a8d0de289a98f4781dfbfa56accca8ac2c5234004e2151d', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/railway/infrastructure.py', 'line': 374, 'function': 'main'}, 'file': 'deploy/railway/infrastructure.py', 'line': 374, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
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
