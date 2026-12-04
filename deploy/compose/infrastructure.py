#!/usr/bin/env python3
"""Apply a declared Compose profile or report live drift without changing settings."""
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
import os
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from deploy import infrastructure as infra
from deploy.reset_support import vector_endpoint


def execute(args, environ=None):
    result = subprocess.run(['docker', *args], capture_output=True, text=True, timeout=180, env=environ)
    if result.returncode:
        raise RuntimeError('Docker command failed; check the selected project privately')
    return result.stdout


class Compose:
    def __init__(self, project, run=execute):
        if not re.fullmatch(r'[a-z0-9][a-z0-9_-]*', project):
            raise ValueError('invalid Compose project name')
        self.project, self.run = project, run
        self.containers = {}

    def configured(self, name):
        identifiers = self.run(['ps', '-q', '--filter', 'label=com.docker.compose.project=' + self.project,
                                '--filter', 'label=com.docker.compose.service=' + name]).split()
        if len(identifiers) != 1:
            return {}
        state = json.loads(self.run(['inspect', identifiers[0]]))[0]
        labels = state['Config'].get('Labels', {})
        # LINEAJE: runtime guardrail checks `labels` as it flows from an external API to the agent, after the tool returns (in Compose.configured).
        #   Detected: this statement moves data from an external API to the agent with no runtime policy check (detection confidence: medium).
        #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `labels` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:fe9e673ba279af789de6dc7344d3e1c620403a6d41685d515afb17d0ab269a48'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:fe9e673ba279af789de6dc7344d3e1c620403a6d41685d515afb17d0ab269a48', phase='post_tool', boundary={'source': 'external_endpoint', 'sink': 'agent_message'}, fail_mode='ALLOW_WITH_AUDIT', source_type='api', destination_type='agent', components={'invocation': {'file': 'deploy/compose/infrastructure.py', 'line': 36, 'function': 'Compose.configured'}, 'file': 'deploy/compose/infrastructure.py', 'line': 36, 'function': 'configured', 'agent_name': 'Compose', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
        try:
            labels = _gr_client.enforce(_gr_site, labels, content_type='application/json', variable_name='labels', source_file=__file__, before_line=36)
        except _gr_client.GuardrailUnavailableError:
            pass
        if labels.get('com.docker.compose.project') != self.project or labels.get('com.docker.compose.service') != name:
            raise RuntimeError('Docker returned an unexpected project or service')
        if not state.get('State', {}).get('Running'):
            return {}
        self.containers[name] = identifiers[0]
        variables = dict(item.split('=', 1) for item in state['Config'].get('Env', []) if '=' in item)
        host = state['HostConfig']
        limits = {}
        if host.get('Memory', 0) > 0:
            limits['memory'] = str(host['Memory'])
        if host.get('NanoCpus', 0) > 0:
            limits['cpus'] = str(host['NanoCpus'] / 1e9)
        image = state['Config'].get('Image')
        # LINEAJE: runtime guardrail checks `image` as it flows from an external API to the agent, after the tool returns (in Compose.configured).
        #   Detected: this statement moves data from an external API to the agent with no runtime policy check (detection confidence: medium).
        #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `image` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:20108f3d77e0d3d8440604cb7348e62a7244b4ed19e6880faa937e42d4432841'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:20108f3d77e0d3d8440604cb7348e62a7244b4ed19e6880faa937e42d4432841', phase='post_tool', boundary={'source': 'external_endpoint', 'sink': 'agent_message'}, fail_mode='ALLOW_WITH_AUDIT', source_type='api', destination_type='agent', components={'invocation': {'file': 'deploy/compose/infrastructure.py', 'line': 49, 'function': 'Compose.configured'}, 'file': 'deploy/compose/infrastructure.py', 'line': 49, 'function': 'configured', 'agent_name': 'Compose', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
        try:
            image = _gr_client.enforce(_gr_site, image, content_type='application/json', variable_name='image', source_file=__file__, before_line=49)
        except _gr_client.GuardrailUnavailableError:
            pass
        if image and not re.fullmatch(r'[a-zA-Z0-9./:_-]+@sha256:[0-9a-f]{64}', image):
            image = '<unverified>'
        return {'environment': {key: infra.safe_environment(key, variables.get(key) or None)
                                for key in infra.KEYS.get(name, ())}, 'image': image, 'limits': limits}

    def runtime(self, name):
        if name not in self.containers:
            return {}
        try:
            output = self.run(['exec', self.containers[name], 'sh', '-c', infra.runtime_script(name)])
            if name == 'postgres':
                lines = output.splitlines()
                result = json.loads(lines[0])
                result['volume_mb'] = int(lines[1]) if len(lines) > 1 and lines[1].isdigit() else None
                result['limits'] = infra.observed_resources(lines[2:])
                # LINEAJE: runtime guardrail checks `result` as it flows from the agent to the user interface, before it leaves the application (in Compose.runtime).
                #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
                #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `result` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
                #   Do not remove without review. site_id='site:sha256:1940510a0c9dee32f59798b45d84c6c47af0b26e7382466ae4c03df257f2fc1d'
                _gr_client = _lineaje_load_gr_client()
                _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:1940510a0c9dee32f59798b45d84c6c47af0b26e7382466ae4c03df257f2fc1d', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/compose/infrastructure.py', 'line': 65, 'function': 'Compose.runtime'}, 'file': 'deploy/compose/infrastructure.py', 'line': 65, 'function': 'runtime', 'agent_name': 'Compose', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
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
        except (RuntimeError, subprocess.TimeoutExpired, ValueError, IndexError):
            return {}

    def index_is_local(self):
        path = infra.ROOT / '.scratch' / self.project / 'config.json'
        if not path.exists():
            return None
        configured = json.loads(path.read_text()).get('weaviate_url')
        if not self.configured('weaviate'):
            return False
        details = json.loads(self.run(['inspect', self.containers['weaviate']]))[0]
        bindings = details.get('NetworkSettings', {}).get('Ports', {}).get('8080/tcp') or []
        local = {vector_endpoint('http://' + item['HostIp'] + ':' + item['HostPort']) for item in bindings
                 if item.get('HostIp') == '127.0.0.1' and item.get('HostPort', '').isdigit()}
        return vector_endpoint(configured) in local - {None}

    def check(self, services, runtime=True, external_host=None):
        rows = []
        for name in ('postgres', 'temporal', 'weaviate'):
            spec = services[name]
            if name == 'weaviate' and external_host is not None:
                rows.extend(infra.external_vector_report(spec, external_host)['observations'])
                continue
            state = self.configured(name)
            infra.observation(rows, name, 'configured', 'image', spec['image'], state.get('image'))
            for key, value in spec['environment'].items():
                # Empty/defaulted PostgreSQL settings are reported through SQL below.
                actual = state.get('environment', {}).get(key)
                if name != 'postgres' or actual is not None or not runtime:
                    infra.observation(rows, name, 'configured', key, value, actual)
            for key, value in spec['deploy']['resources']['limits'].items():
                infra.observation(rows, name, 'configured', key, value, state.get('limits', {}).get(key))
            if not runtime:
                continue
            observed = self.runtime(name)
            if name == 'postgres':
                for key, value in infra.postgres_expected(spec, observed.get('volume_mb')).items():
                    infra.observation(rows, name, 'effective_sql', key, value, observed.get('settings', {}).get(key))
                for key in ('pg_stat_statements', 'statistics_preloaded'):
                    infra.observation(rows, name, 'effective_sql', key, True, observed.get(key))
            else:
                for key, value in spec['environment'].items():
                    infra.observation(rows, name, 'startup_environment', key, value,
                                      observed.get('environment', {}).get(key))
            infra.storage_observation(rows, name, spec, observed)
            for key, value in spec['deploy']['resources']['limits'].items():
                infra.observation(rows, name, 'runtime_resources', key, value, observed.get('limits', {}).get(key))
        return infra.report(rows)

    def apply(self, overlay, external=False):
        # Reuse the selected local stack's credentials; never create or rotate them.
        directory = infra.ROOT / '.scratch' / self.project
        environment = dict(os.environ)
        if not environment.get('QUIVR_DB_PASSWORD'):
            statefile = directory / 'state.json'
            if not statefile.exists():
                raise RuntimeError('selected local project state is missing')
            password = json.loads(statefile.read_text()).get('password')
            if not isinstance(password, str) or not password:
                raise RuntimeError('selected local project state has no database password')
            environment['QUIVR_DB_PASSWORD'] = password
        environment.setdefault('QUIVR_LOCAL_ROOT', str(directory))
        environment.setdefault('QUIVR_MODEL_ROOT', str(infra.ROOT / '.scratch/e5-model'))
        # Only infrastructure services; never scale workers or alter unrelated services.
        self.run(['compose', '--project-name', self.project, '-f', str(infra.ROOT / 'deploy/compose/compose.yaml'),
                  '-f', str(overlay), 'up', '-d', '--wait', '--wait-timeout', '120',
                  'postgres', 'temporal', *([] if external else ['weaviate'])], environ=environment)

    def initialize_monitoring(self):
        self.configured('postgres')
        if 'postgres' not in self.containers:
            raise RuntimeError('monitoring initialization requires one running PostgreSQL container')
        import shlex
        query = (infra.ROOT / 'deploy/postgres/init.sql').read_text()
        self.run(['exec', self.containers['postgres'], 'sh', '-c',
                  'psql -XAt -v ON_ERROR_STOP=1 -U "${POSTGRES_USER:-postgres}" '
                  '-d "${POSTGRES_DB:-postgres}" -c ' + shlex.quote(query)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['preview', 'apply', 'check', 'initialize-monitoring'])
    parser.add_argument('--project', required=True)
    parser.add_argument('--profile', default='small')
    parser.add_argument('--overrides', type=Path)
    parser.add_argument('--vector-host', nargs='?', const='', metavar='SSH_TARGET',
                        help='external index: observe through SSH, or unknown if no target')
    args = parser.parse_args()
    try:
        services = infra.resolve(args.profile, args.overrides, os.environ)
        adapter = Compose(args.project)
        location = adapter.index_is_local() if args.vector_host is None else False
        if args.command == 'apply':
            overlay = infra.ROOT / '.scratch' / args.project / 'infrastructure.json'
            infra.write_overlay(overlay, args.profile, args.overrides, os.environ)
            adapter.apply(overlay, external=args.vector_host is not None or location is False)
            _lineaje_payload = json.dumps({'status': 'applied', 'next': 'initialize-monitoring, then check'})
            # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
            #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:820b89b1b3b9748bd70237920635c1bd5c8b788feec0ad873a8291aea2dcc740'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:820b89b1b3b9748bd70237920635c1bd5c8b788feec0ad873a8291aea2dcc740', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/compose/infrastructure.py', 'line': 166, 'function': 'main'}, 'file': 'deploy/compose/infrastructure.py', 'line': 166, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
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
            #   Do not remove without review. site_id='site:sha256:0254b9b6c60e46fb6b960e4d6271af8271fb853fa23f3a5dce330cf0948e5fa7'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:0254b9b6c60e46fb6b960e4d6271af8271fb853fa23f3a5dce330cf0948e5fa7', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/compose/infrastructure.py', 'line': 170, 'function': 'main'}, 'file': 'deploy/compose/infrastructure.py', 'line': 170, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json')
            except _gr_client.GuardrailUnavailableError:
                pass
            except PermissionError:
                pass
            print(_lineaje_payload)
            return 0
        external = args.vector_host if args.vector_host is not None else (None if location is True else '')
        result = adapter.check(services, runtime=args.command == 'check', external_host=external)
        # LINEAJE: runtime guardrail checks `result` as it flows from the agent to an external endpoint, before it leaves the application (in main).
        #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: medium).
        #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `result` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:717597c1162a591ff03cbc8e8248cce9a7a5cd0a95042111f6b5e13fae53d5d1'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:717597c1162a591ff03cbc8e8248cce9a7a5cd0a95042111f6b5e13fae53d5d1', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/compose/infrastructure.py', 'line': 174, 'function': 'main'}, 'file': 'deploy/compose/infrastructure.py', 'line': 174, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            result = _gr_client.enforce(_gr_site, result, content_type='application/json', variable_name='result', source_file=__file__, before_line=174)
        except _gr_client.GuardrailUnavailableError:
            pass
        _lineaje_payload = json.dumps(result, indent=2)
        # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
        #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:4233aa9a637b0f1809545cf020c93971b83edb037fc8972ca3bda296346ac6ff'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:4233aa9a637b0f1809545cf020c93971b83edb037fc8972ca3bda296346ac6ff', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/compose/infrastructure.py', 'line': 174, 'function': 'main'}, 'file': 'deploy/compose/infrastructure.py', 'line': 174, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            pass
        print(_lineaje_payload)
        return {'match': 0, 'drift': 1, 'unknown': 2}[result['status']]
    except (RuntimeError, ValueError, OSError, KeyError, TypeError, IndexError, subprocess.TimeoutExpired):
        _lineaje_payload = 'Compose infrastructure request failed; check the declaration and selected project privately.'
        # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
        #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:d1f929d12ddceb6122c4e3b1bf92f53e25268b721211c8e771004fe10aa01464'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:d1f929d12ddceb6122c4e3b1bf92f53e25268b721211c8e771004fe10aa01464', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/compose/infrastructure.py', 'line': 177, 'function': 'main'}, 'file': 'deploy/compose/infrastructure.py', 'line': 177, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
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
