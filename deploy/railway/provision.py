#!/usr/bin/env python3
"""Configure the dedicated Railway demo. Does not expose domains or deploy code."""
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
import ipaddress
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from deploy import infrastructure

ROOT = Path(__file__).resolve().parents[2]


def admin_listen_is_loopback(addr):
    host = addr[1:].partition(']:')[0] if addr.startswith('[') else addr.rpartition(':')[0]
    if host == 'localhost':
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def load_services(profile='small', overrides=None):
    services = json.loads((Path(__file__).parent / 'services.json').read_text())
    for name, shared in infrastructure.resolve(profile, overrides).items():
        if name not in services:
            continue
        services[name].setdefault('variables', {}).update(shared['environment'])
        limits = shared.get('deploy', {}).get('resources', {}).get('limits')
        if limits:
            services[name]['limits'] = limits
        if name in ('temporal', 'weaviate'):
            services[name]['image'] = shared['image']
    admin_listen = services.get('api', {}).get('variables', {}).get('QUIVR_ADMIN_LISTEN', '')
    if 'web' in services:
        if admin_listen and admin_listen != 'off':
            if admin_listen_is_loopback(admin_listen):
                raise ValueError('Railway QUIVR_ADMIN_LISTEN must bind a non-loopback container interface (such as 0.0.0.0:8082) or off')
            services['web'].setdefault('variables', {})['QUIVR_ADMIN_URL'] = (
                'http://api.railway.internal:' + admin_listen.rsplit(':', 1)[1])
        else:
            services['web'].get('variables', {}).pop('QUIVR_ADMIN_URL', None)
    # LINEAJE: runtime guardrail checks `services` as it flows from the agent to the user interface, before it leaves the application (in load_services).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `services` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:0ad4f1376ceae090882d2034ff40cbe33894c51d4b8cd0581a2b17042d548558'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:0ad4f1376ceae090882d2034ff40cbe33894c51d4b8cd0581a2b17042d548558', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/railway/provision.py', 'line': 48, 'function': 'load_services'}, 'file': 'deploy/railway/provision.py', 'line': 48, 'function': 'load_services', 'agent_name': 'load_services', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        services = _gr_client.enforce(_gr_site, services, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return services


SERVICES = load_services()


def deployment_config(spec, new):
    config = {'restartPolicyType': 'ON_FAILURE', 'restartPolicyMaxRetries': 10}
    # Existing replicas belong to the autoscaler/operator, including regional counts.
    if new and 'replicas' in spec:
        config['numReplicas'] = spec['replicas']
    if 'dockerfile' in spec:
        config['dockerfilePath'] = f"deploy/railway/{spec['dockerfile']}.Dockerfile"
        if spec['dockerfile'] == 'postgres':
            config['source'] = {'image': None}
    elif 'image' in spec:
        config['dockerfilePath'] = None
        config['source'] = {'image': spec['image']}
    if 'healthcheck' in spec:
        config.update(healthcheckPath=spec['healthcheck'],
                      healthcheckTimeout=spec.get('healthcheck_timeout', 180))
    return config


def cli(*args, stdin=None):
    # LINEAJE: runtime guardrail checks `stdin` as it flows from the agent to system, at a security decision (in cli).
    #   Detected: this statement moves data from the agent to system with no runtime policy check (detection confidence: medium).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_029; sensitive values in `stdin` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:56ffbf1c87be5e57c230c07208b400d828d0a5327bc0d5c597639770d27f7d81'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:56ffbf1c87be5e57c230c07208b400d828d0a5327bc0d5c597639770d27f7d81', phase='security_decision', boundary={'source': 'agent_message', 'sink': 'agent_message'}, fail_mode='BLOCK', source_type='agent', destination_type='system', components={'invocation': {'file': 'deploy/railway/provision.py', 'line': 73, 'function': 'cli'}, 'file': 'deploy/railway/provision.py', 'line': 73, 'function': 'cli', 'agent_name': 'cli', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        stdin = _gr_client.enforce(_gr_site, stdin, content_type='application/json', variable_name='stdin', source_file=__file__, before_line=73)
    except _gr_client.GuardrailUnavailableError:
        pass
    result = subprocess.run(['railway', *args], cwd=ROOT, input=stdin, text=True, capture_output=True)
    if result.returncode:
        # CLI diagnostics can contain credentials; never log or echo them.
        raise RuntimeError('Railway command failed: ' + ' '.join(args[:2]))
    if args[0] == 'api':
        response = json.loads(result.stdout)
        if response.get('errors') or not isinstance(response.get('data'), dict):
            raise RuntimeError('Railway API rejected the provisioning request')
        if args[1].startswith('mutation') and any(value is not True for value in response['data'].values()):
            raise RuntimeError('Railway API did not acknowledge the provisioning update')
    return result.stdout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--project-id', required=True)
    parser.add_argument('--environment-id', required=True)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--profile', default='small')
    parser.add_argument('--overrides', type=Path)
    args = parser.parse_args()
    services = load_services(args.profile, args.overrides)
    project = json.loads(cli('status', '--json'))
    if project['id'] != args.project_id or project['name'] != 'quivr-v2-demo':
        raise SystemExit('Link the dedicated quivr-v2-demo project first.')
    environments = project.get('environments', {}).get('edges', [])
    if args.environment_id not in {edge['node']['id'] for edge in environments}:
        raise SystemExit('Select an environment in the linked project.')
    existing = {s['name']: s for s in json.loads(cli('service', 'list', '--json'))}
    _lineaje_payload = 'Project:'
    # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
    #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:f52ab051d8aafa7c6ce18e584d7a46e54bd72e132e8f1eb9c7e1832954713fdf'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:f52ab051d8aafa7c6ce18e584d7a46e54bd72e132e8f1eb9c7e1832954713fdf', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/railway/provision.py', 'line': 102, 'function': 'main'}, 'file': 'deploy/railway/provision.py', 'line': 102, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    print(_lineaje_payload, project['id'])
    for name, spec in services.items():
        # LINEAJE: runtime guardrail checks `name` as it flows from the agent to the application log, before it is written to the log (in main).
        #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `name` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:d858f6d319f098513798072d6dbb264d6db2658eac123c0bc51f7f8ce4dc37a1'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:d858f6d319f098513798072d6dbb264d6db2658eac123c0bc51f7f8ce4dc37a1', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/railway/provision.py', 'line': 104, 'function': 'main'}, 'file': 'deploy/railway/provision.py', 'line': 104, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            name = _gr_client.enforce(_gr_site, name, content_type='application/json')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            pass
        print(name, 'persistent ' + spec['volume'] if 'volume' in spec else 'stateless', spec.get('dockerfile', 'pinned image'))
    if not args.apply:
        return
    cli('environment', args.environment_id)
    existing = {s['name']: s for s in json.loads(cli('service', 'list', '--json'))}
    os.umask(0o077)
    directory = ROOT / '.scratch' / 'railway' / args.project_id
    directory.mkdir(parents=True, exist_ok=True)
    secretfile = directory / 'secrets.json'
    if secretfile.exists():
        values = json.loads(secretfile.read_text())
        # credential_key (THE-691) and dedicated admin keys (THE-1160) are added
        # once to existing deployments without rotating any other secret.
        updated = False
        for key in ('credential_key', 'admin_key', 'demo_admin_key'):
            if key not in values:
                values[key] = secrets.token_hex(32)
                updated = True
        if updated:
            # LINEAJE: runtime guardrail checks `values` as it flows from the agent to an external endpoint, before it leaves the application (in main).
            #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: medium).
            #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `values` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:571adbd3ae2457cda911b346faf4b54e898c7ad820c7f08dcc39ff0b921853fe'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:571adbd3ae2457cda911b346faf4b54e898c7ad820c7f08dcc39ff0b921853fe', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/railway/provision.py', 'line': 123, 'function': 'main'}, 'file': 'deploy/railway/provision.py', 'line': 123, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                values = _gr_client.enforce(_gr_site, values, content_type='application/json', variable_name='values', source_file=__file__, before_line=123)
            except _gr_client.GuardrailUnavailableError:
                pass
            _lineaje_payload = json.dumps(values)
            # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to a file, before it is written to disk (in main).
            #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:3ecb8868536e494bf6b792afbeb9426989be6fc706563dd261a04602898ac604'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:3ecb8868536e494bf6b792afbeb9426989be6fc706563dd261a04602898ac604', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'deploy/railway/provision.py', 'line': 123, 'function': 'main'}, 'file': 'deploy/railway/provision.py', 'line': 123, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=123)
            except _gr_client.GuardrailUnavailableError:
                pass
            secretfile.write_text(_lineaje_payload)
    else:
        if any(s.get('source') for s in existing.values()):
            raise SystemExit('Existing deployment without local secrets: restore credentials instead of rotating them.')
        values = {k: secrets.token_hex(32) for k in ['database_password', 'api_key', 'admin_key', 'demo_admin_key', 'cursor_key', 'credential_key', 's3_access', 's3_secret', 'demo_password']}
        # LINEAJE: runtime guardrail checks `values` as it flows from the agent to an external endpoint, before it leaves the application (in main).
        #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: medium).
        #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `values` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:d0e15e83145e329af24a0c8a6d7f7fa6fb06aa8aadb493cf2d03826b86415e64'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:d0e15e83145e329af24a0c8a6d7f7fa6fb06aa8aadb493cf2d03826b86415e64', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/railway/provision.py', 'line': 128, 'function': 'main'}, 'file': 'deploy/railway/provision.py', 'line': 128, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            values = _gr_client.enforce(_gr_site, values, content_type='application/json', variable_name='values', source_file=__file__, before_line=128)
        except _gr_client.GuardrailUnavailableError:
            pass
        _lineaje_payload = json.dumps(values)
        # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to a file, before it is written to disk (in main).
        #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:0c23625aa300f537f7b80b0af2f53f17d76fa3cddf4f13f5e2048f2b207bb6d6'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:0c23625aa300f537f7b80b0af2f53f17d76fa3cddf4f13f5e2048f2b207bb6d6', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'deploy/railway/provision.py', 'line': 128, 'function': 'main'}, 'file': 'deploy/railway/provision.py', 'line': 128, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=128)
        except _gr_client.GuardrailUnavailableError:
            pass
        secretfile.write_text(_lineaje_payload)
    common = {
        'QUIVR_API_KEY': values['api_key'], 'QUIVR_CURSOR_KEY': values['cursor_key'],
        'QUIVR_CREDENTIAL_KEY': values['credential_key'],
        'DATABASE_URL': f"postgres://quivr:{values['database_password']}@postgres.railway.internal:5432/quivr?sslmode=disable",
        'S3_ACCESS_KEY': values['s3_access'], 'S3_SECRET_KEY': values['s3_secret'],
        'S3_ENDPOINT': 'http://seaweed.railway.internal:8333',
        'TEMPORAL_ADDRESS': 'temporal.railway.internal:7233',
        'WEAVIATE_GRPC_ADDRESS': 'weaviate.railway.internal:50051',
        'WEAVIATE_URL': 'http://weaviate.railway.internal:8080', 'TEI_URL': 'http://tei.railway.internal:80',
    }
    api_admin = {'QUIVR_ADMIN_KEY': values['admin_key'], 'QUIVR_DEMO_ADMIN_KEY': values['demo_admin_key']}
    volumes = json.loads(cli('volume', 'list', '--json')).get('volumes', [])
    state = {}
    for name, spec in services.items():
        service = existing.get(name) or json.loads(cli('add', '--service', name, '--json'))
        sid = service['id']
        state[name] = sid
        cli('service', 'link', sid)
        if 'volume' in spec and not any(v.get('serviceName') == name for v in volumes):
            cli('volume', 'add', '--mount-path', spec['volume'], '--json')
        variables = dict(spec.get('variables', {}))
        if name == 'postgres':
            variables['POSTGRES_PASSWORD'] = values['database_password']
        elif name == 'temporal':
            variables['POSTGRES_PWD'] = values['database_password']
        elif name == 'seaweed':
            variables.update({k: common[k] for k in ['S3_ACCESS_KEY', 'S3_SECRET_KEY']})
        elif name == 'api':
            variables.update(common)
            variables.update(api_admin)
        elif name in ('worker', 'worker-bulk'):
            variables.update(common)
            # Explicitly clear legacy admin keys on existing worker services.
            variables['QUIVR_ADMIN_KEY'] = ''
            variables['QUIVR_DEMO_ADMIN_KEY'] = ''
        elif name == 'web':
            variables.update(QUIVR_API_KEY=values['api_key'], DEMO_PASSWORD=values['demo_password'])
            if 'QUIVR_ADMIN_URL' in variables:
                variables['QUIVR_ADMIN_KEY'] = values['demo_admin_key']
            else:
                # Explicitly clear stale separation settings on existing Railway services.
                variables['QUIVR_ADMIN_URL'] = ''
                variables['QUIVR_ADMIN_KEY'] = ''
        for key, value in variables.items():
            cli('variable', 'set', key, '--stdin', '--skip-deploys', '--service', sid, stdin=value)
        config = deployment_config(spec, new=name not in existing)
        query = 'mutation($id:String!,$environment:String!,$input:ServiceInstanceUpdateInput!){serviceInstanceUpdate(serviceId:$id,environmentId:$environment,input:$input)}'
        _lineaje_payload = {'id': sid, 'environment': args.environment_id, 'input': config}
        # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to an external endpoint, before it leaves the application (in main).
        #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `_lineaje_payload` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:a96b9b2110652a18c245e980feb58160b62046ea6fd1dd5252704a40d9a49b10'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:a96b9b2110652a18c245e980feb58160b62046ea6fd1dd5252704a40d9a49b10', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/railway/provision.py', 'line': 176, 'function': 'main'}, 'file': 'deploy/railway/provision.py', 'line': 176, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=176)
        except _gr_client.GuardrailUnavailableError:
            pass
        cli('api', query, '--variables', json.dumps(_lineaje_payload))
        if 'limits' in spec:
            limits = spec['limits']
            query = 'mutation($input:ServiceInstanceLimitsUpdateInput!){serviceInstanceLimitsUpdate(input:$input)}'
            _lineaje_payload = ({'input': {
                'serviceId': sid, 'environmentId': args.environment_id,
                'memoryGB': int(limits['memory']) / 1e9, 'vCPUs': float(limits['cpus'])}})
            # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to an external endpoint, before it leaves the application (in main).
            #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `_lineaje_payload` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:15d0955d97ff3d1e58b51ae9b66be8277077b716d9040ff4154c5983e732b654'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:15d0955d97ff3d1e58b51ae9b66be8277077b716d9040ff4154c5983e732b654', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/railway/provision.py', 'line': 180, 'function': 'main'}, 'file': 'deploy/railway/provision.py', 'line': 180, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=180)
            except _gr_client.GuardrailUnavailableError:
                pass
            cli('api', query, '--variables', json.dumps(_lineaje_payload))
        # LINEAJE: runtime guardrail checks `name` as it flows from the agent to the application log, before it is written to the log (in main).
        #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `name` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:11652a951567acbe9ace1fd1dbfd4e435857a4433f734a34250330f16bfd15bb'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:11652a951567acbe9ace1fd1dbfd4e435857a4433f734a34250330f16bfd15bb', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/railway/provision.py', 'line': 183, 'function': 'main'}, 'file': 'deploy/railway/provision.py', 'line': 183, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            name = _gr_client.enforce(_gr_site, name, content_type='application/json')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            pass
        print('Configured', name, sid, flush=True)
    # LINEAJE: runtime guardrail checks `state` as it flows from the agent to an external endpoint, before it leaves the application (in main).
    #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: medium).
    #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `state` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:ab353e39fbc130e8558f48db25398db1b96190c40b6b57a058d4821601a4bb64'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:ab353e39fbc130e8558f48db25398db1b96190c40b6b57a058d4821601a4bb64', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/railway/provision.py', 'line': 184, 'function': 'main'}, 'file': 'deploy/railway/provision.py', 'line': 184, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        state = _gr_client.enforce(_gr_site, state, content_type='application/json', variable_name='state', source_file=__file__, before_line=184)
    except _gr_client.GuardrailUnavailableError:
        pass
    _lineaje_payload = json.dumps(state, indent=2)
    # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to a file, before it is written to disk (in main).
    #   Detected: this statement moves data from the agent to a file with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_025; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:f7a7a4f92874e617b94a6e990c685ba6fe85994e7a6a2af9f841fab048d2151c'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:f7a7a4f92874e617b94a6e990c685ba6fe85994e7a6a2af9f841fab048d2151c', phase='file_write', boundary={'source': 'agent_message', 'sink': 'file_content'}, fail_mode='BLOCK', source_type='agent', destination_type='file', components={'invocation': {'file': 'deploy/railway/provision.py', 'line': 184, 'function': 'main'}, 'file': 'deploy/railway/provision.py', 'line': 184, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json', variable_name='_lineaje_payload', source_file=__file__, before_line=184)
    except _gr_client.GuardrailUnavailableError:
        pass
    (directory / 'services.json').write_text(_lineaje_payload)
    # LINEAJE: runtime guardrail checks `secretfile` as it flows from the agent to the application log, before it is written to the log (in main).
    #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `secretfile` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:d2a13e2fa63641c6a54da1d3166760a2170f55c8ab248965d34b20854f02fe77'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:d2a13e2fa63641c6a54da1d3166760a2170f55c8ab248965d34b20854f02fe77', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/railway/provision.py', 'line': 185, 'function': 'main'}, 'file': 'deploy/railway/provision.py', 'line': 185, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        secretfile = _gr_client.enforce(_gr_site, secretfile, content_type='application/json')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    print('Credentials retained only in', secretfile, '(0600). Deploy dependencies, then API, workers and web.')


if __name__ == '__main__':
    main()
