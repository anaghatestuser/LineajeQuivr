#!/usr/bin/env python3
"""Render, install or observe an authenticated index host (Ubuntu 24.04)."""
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
import copy
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from deploy import infrastructure as infra

CONFIG = Path('/etc/quivr-vector-host')
DATA = Path('/var/lib/quivr-vector-host')
SYSTEMD = Path('/etc/systemd/system')
CADDY = 'caddy:2.10.2@sha256:c3d7ee5d2b11f9dc54f947f68a734c84e9c9666c92c88a7f30b9cba5da182adb'
AUTH = infra.VECTOR_HOST_AUTH
KEY_ENV = 'AUTHENTICATION_APIKEY_ALLOWED_KEYS'
KEY_PATTERN = r'[A-Za-z0-9_.-]{16,256}'
PROJECT = 'quivr-vector-host'
COMPOSE = ['docker', 'compose', '-f', str(CONFIG / 'compose.json')]
HOST_UNIT = 'quivr-vector-host.service'
FIREWALL_UNIT = 'quivr-vector-firewall.service'


def run(args, timeout=600):
    # LINEAJE: runtime guardrail checks `args` as it flows from the agent to system, at a security decision (in run).
    #   Detected: this statement moves data from the agent to system with no runtime policy check (detection confidence: medium).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_029; sensitive values in `args` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:b33ebb37264fb02f30997f1574c3b634dc268e48b74f921660b0e5c5d972adc8'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:b33ebb37264fb02f30997f1574c3b634dc268e48b74f921660b0e5c5d972adc8', phase='security_decision', boundary={'source': 'agent_message', 'sink': 'agent_message'}, fail_mode='BLOCK', source_type='agent', destination_type='system', components={'invocation': {'file': 'deploy/vector-host/host.py', 'line': 35, 'function': 'run'}, 'file': 'deploy/vector-host/host.py', 'line': 35, 'function': 'run', 'agent_name': 'run', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        args = _gr_client.enforce(_gr_site, args, content_type='application/json', variable_name='args', source_file=__file__, before_line=35)
    except _gr_client.GuardrailUnavailableError:
        pass
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        # Never echo Docker environment, command input or external diagnostics.
        raise RuntimeError('Host command failed; inspect the host privately')
    return result.stdout


def options(args):
    if not re.fullmatch(r'(?=.{1,253}$)[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?', args.hostname) or '.' not in args.hostname:
        raise ValueError('use a DNS hostname')
    if any(not label or len(label) > 63 or label.startswith('-') or label.endswith('-')
           for label in args.hostname.split('.')):
        raise ValueError('invalid DNS hostname')
    cidrs = sorted({str(ipaddress.ip_network(value, strict=True)) for value in args.operator_cidr})
    if not cidrs or any(ipaddress.ip_network(value).prefixlen == 0 for value in cidrs):
        raise ValueError('SSH needs restricted operator CIDRs')
    if not re.fullmatch(r'/dev/[A-Za-z0-9_./-]+', args.data_device):
        raise ValueError('use an explicit data device under /dev')
    spec = copy.deepcopy(infra.resolve(args.profile, args.overrides)['weaviate'])
    spec['environment'].update(AUTH)
    return {'hostname': args.hostname, 'operator_cidrs': cidrs, 'data_device': args.data_device,
            'weaviate': spec}


def assets(settings, uuid='UNMOUNTED'):
    # LINEAJE: runtime guardrail checks `settings` as it flows from the agent to an external endpoint, before it leaves the application (in assets).
    #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: medium).
    #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `settings` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:bc802d9eb4a8a0e545432f1d0f852d56c01f604d503681df30c7832c7cecf0ea'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:bc802d9eb4a8a0e545432f1d0f852d56c01f604d503681df30c7832c7cecf0ea', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/vector-host/host.py', 'line': 60, 'function': 'assets'}, 'file': 'deploy/vector-host/host.py', 'line': 60, 'function': 'assets', 'agent_name': 'assets', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        settings = _gr_client.enforce(_gr_site, settings, content_type='application/json', variable_name='settings', source_file=__file__, before_line=60)
    except _gr_client.GuardrailUnavailableError:
        pass
    settings = copy.deepcopy(settings)
    spec = settings['weaviate']
    # Settings persisted before gRPC used Weaviate's default port.
    grpc_port = spec['environment'].setdefault('GRPC_PORT', '50051')
    logging = {'driver': 'json-file', 'options': {'max-size': '20m', 'max-file': '5'}}
    def bind(source, destination, readonly=False):
        return {'type': 'bind', 'source': str(source), 'target': destination,
                'read_only': readonly, 'bind': {'create_host_path': False}}
    # The pinned server defaults its persisted cluster identity to os.Hostname.
    # Keep it stable across container recreation as well as machine restarts.
    index = {'image': spec['image'], 'hostname': 'quivr-vector-host', 'environment': spec['environment'],
             'env_file': [str(CONFIG / 'weaviate.env')], 'restart': 'no',
             'deploy': spec['deploy'], 'logging': logging,
             'volumes': [bind(DATA / 'index', '/var/lib/weaviate')], 'networks': ['index']}
    proxy = {'image': CADDY, 'restart': 'no', 'ports': ['443:443/tcp'], 'logging': logging,
             'volumes': [bind(CONFIG / 'Caddyfile', '/etc/caddy/Caddyfile', True),
                         bind(DATA / 'certificates', '/data')], 'networks': ['index']}
    model = {'name': PROJECT, 'services': {'weaviate': index, 'proxy': proxy},
             'networks': {'index': {'driver': 'bridge'}}}
    proxy_config = ('{\n  admin off\n  auto_https disable_redirects\n}\n'
                    + settings['hostname'] + ' {\n  tls {\n    issuer acme {\n'
                    '      disable_http_challenge\n    }\n  }\n'
                    f"  reverse_proxy /weaviate.v1.Weaviate/* h2c://weaviate:{grpc_port}\n"
                    '  reverse_proxy weaviate:8080\n}\n')
    # Own table only; do not flush the machine's or Docker's rules. The forward
    # hook runs after Docker, so ACCEPT in Docker cannot bypass our policy.
    input_rules = ['ct state established,related accept', 'iifname "lo" accept',
                   'tcp dport 443 accept']
    for cidr in settings['operator_cidrs']:
        family = 'ip6' if ':' in cidr else 'ip'
        input_rules.append(f'{family} saddr {cidr} tcp dport 22 accept')
    firewall = ('table inet quivr_vector_host {\n chain input {\n'
                '  type filter hook input priority 10; policy drop;\n  '
                + ';\n  '.join(input_rules) + ';\n }\n chain forward {\n'
                '  type filter hook forward priority 10; policy accept;\n'
                '  ct state established,related accept\n'
                '  iifname "docker*" accept\n  iifname "br-*" accept\n'
                '  ct status dnat tcp dport 443 accept\n  drop\n }\n}\n')
    guard = ('#!/bin/sh\nset -eu\n'
             + 'test "$(findmnt -n -o UUID --mountpoint ' + str(DATA) + ')" = ' + shlex.quote(uuid) + '\n'
             'exec docker compose --project-name quivr-vector-host -f /etc/quivr-vector-host/compose.json '
             'up --abort-on-container-exit --remove-orphans --no-color\n')
    unit = ('[Unit]\nDescription=Authenticated vector index host\n'
            'RequiresMountsFor=/var/lib/quivr-vector-host\nAfter=docker.service quivr-vector-firewall.service\n'
            'Requires=quivr-vector-firewall.service\nBindsTo=docker.service\nPartOf=docker.service\n'
            '[Service]\nExecStart=/bin/sh /etc/quivr-vector-host/run.sh\n'
            'ExecStop=/usr/bin/docker compose --project-name quivr-vector-host '
            '-f /etc/quivr-vector-host/compose.json down\nRestart=always\nRestartSec=5\n'
            'TimeoutStopSec=120\n[Install]\nWantedBy=multi-user.target docker.service\n')
    firewall_unit = ('[Unit]\nDescription=Vector host firewall\nBefore=quivr-vector-host.service\n'
                     '[Service]\nType=oneshot\nRemainAfterExit=yes\n'
                     'ExecStart=/bin/sh /etc/quivr-vector-host/firewall.sh\n'
                     '[Install]\nWantedBy=multi-user.target\n')
    # LINEAJE: runtime guardrail checks `model` as it flows from the agent to an external endpoint, before it leaves the application (in assets).
    #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `model` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:92ab67f2abaf26683f962dd45cfcd7806100ad4e8f786ef1309293b65d2fffe8'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:92ab67f2abaf26683f962dd45cfcd7806100ad4e8f786ef1309293b65d2fffe8', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/vector-host/host.py', 'line': 113, 'function': 'assets'}, 'file': 'deploy/vector-host/host.py', 'line': 113, 'function': 'assets', 'agent_name': 'assets', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        model = _gr_client.enforce(_gr_site, model, content_type='application/json', variable_name='model', source_file=__file__, before_line=113)
    except _gr_client.GuardrailUnavailableError:
        pass
    return {'compose.json': json.dumps(model, indent=2) + '\n', 'Caddyfile': proxy_config,
            'settings.json': json.dumps(settings, indent=2) + '\n', 'run.sh': guard,
            'firewall.nft': firewall,
            'firewall.sh': '#!/bin/sh\nset -eu\n'
                           '(if nft list table inet quivr_vector_host >/dev/null 2>&1; then\n'
                           '  printf "delete table inet quivr_vector_host\\n"\nfi\n'
                           'cat /etc/quivr-vector-host/firewall.nft) | nft -f -\n',
            'quivr-vector-host.service': unit, 'quivr-vector-firewall.service': firewall_unit}


def write(path, content, mode=0o600):
    if path.is_symlink():
        raise ValueError('refuse symlink configuration')
    if path.exists() and path.read_text() == content and stat.S_IMODE(path.stat().st_mode) == mode:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.new')
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, mode)
    with os.fdopen(descriptor, 'w') as stream:
        stream.write(content)
    temporary.chmod(mode)
    temporary.replace(path)
    return True


def mount_disk(device, initialize):
    actual = str(Path(device).resolve(strict=True))
    root_source = run(['findmnt', '-n', '-o', 'SOURCE', '--target', '/']).strip()
    root_disks = run(['lsblk', '-s', '-n', '-p', '-o', 'NAME', root_source]).split()
    tree = json.loads(run(['lsblk', '--json', '--output', 'PATH,TYPE,FSTYPE,UUID,MOUNTPOINTS', actual]))['blockdevices']
    if len(tree) != 1 or tree[0]['type'] != 'disk' or tree[0].get('children') or actual in root_disks:
        raise ValueError('data device must be a separate whole disk, not root or a partitioned disk')
    disk = tree[0]
    if any(point and point != str(DATA) for point in disk.get('mountpoints', [])):
        raise ValueError('data disk is mounted elsewhere')
    filesystem = disk.get('fstype')
    if not filesystem:
        signatures = json.loads(run(['wipefs', '--no-act', '--json', actual])).get('signatures', [])
        if not initialize or signatures:
            raise ValueError('blank disk initialization requires --initialize-empty-disk and no signatures')
        run(['mkfs.ext4', actual])
    elif filesystem != 'ext4':
        raise ValueError('existing data filesystem must be ext4; never reformat it')
    uuid = run(['blkid', '-s', 'UUID', '-o', 'value', actual]).strip()
    if not re.fullmatch(r'[0-9a-fA-F-]{36}', uuid):
        raise ValueError('cannot verify data filesystem UUID')
    DATA.mkdir(parents=True, exist_ok=True)
    mounted = subprocess.run(['findmnt', '-n', '-o', 'UUID', '--mountpoint', str(DATA)],
                             capture_output=True, text=True, timeout=10)
    if mounted.returncode == 0 and mounted.stdout.strip() != uuid:
        raise ValueError('another filesystem occupies the data mount')
    if DATA.is_symlink() or (mounted.returncode != 0 and any(DATA.iterdir())):
        raise ValueError('unmounted data directory must be empty and not a symlink')
    fstab = Path('/etc/fstab')
    lines = fstab.read_text().splitlines()
    entry = f'UUID={uuid} {DATA} ext4 defaults,nofail,x-systemd.device-timeout=90s 0 2'
    existing = [line for line in lines if not line.startswith('#') and len(line.split()) > 1
                and line.split()[1] == str(DATA)]
    if existing and existing != [entry]:
        raise ValueError('conflicting data mount in fstab')
    if not existing:
        write(fstab, '\n'.join(lines + [entry]) + '\n', 0o644)
        run(['systemctl', 'daemon-reload'])
    if mounted.returncode != 0:
        run(['mount', str(DATA)])
    if run(['findmnt', '-n', '-o', 'UUID', '--mountpoint', str(DATA)]).strip() != uuid:
        raise ValueError('data mount UUID does not match')
    # LINEAJE: runtime guardrail checks `uuid` as it flows from the agent to the user interface, before it leaves the application (in mount_disk).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `uuid` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:52916c438cef2e24b69b34af0c108eadfe859099709c706d74748d5e0ee5f5f9'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:52916c438cef2e24b69b34af0c108eadfe859099709c706d74748d5e0ee5f5f9', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/vector-host/host.py', 'line': 180, 'function': 'mount_disk'}, 'file': 'deploy/vector-host/host.py', 'line': 180, 'function': 'mount_disk', 'agent_name': 'mount_disk', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        uuid = _gr_client.enforce(_gr_site, uuid, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return uuid


def key(args):
    if args.key_stdin:
        value = sys.stdin.read().strip()
    elif args.api_key_file:
        source = args.api_key_file
        if source.is_symlink() or not source.is_file() or source.stat().st_mode & 0o077:
            raise ValueError('API key file must be private and regular')
        if source.resolve().is_relative_to(ROOT):
            raise ValueError('API key file must stay outside the repository')
        value = source.read_text().strip()
    else:
        value = os.environ.get('WEAVIATE_API_KEY', '')
    if not re.fullmatch(KEY_PATTERN, value):
        raise ValueError('API key must be 16-256 URL-safe characters')
    return value


def apply(settings, args):
    if os.geteuid() != 0:
        raise ValueError('prepare/apply requires root')
    # Preflight credentials and capacity before disk or firewall changes.
    secret = key(args) if args.command == 'apply' else None
    memory = int(settings['weaviate']['deploy']['resources']['limits']['memory'])
    total = int(next(line.split()[1] for line in Path('/proc/meminfo').read_text().splitlines()
                     if line.startswith('MemTotal:'))) * 1024
    if memory + 2 * 1024**3 > total:
        raise ValueError('host RAM must exceed container limit by at least 2 GiB; set a declared override')
    run(['docker', 'compose', 'version'])
    uuid = mount_disk(settings['data_device'], args.initialize_empty_disk)
    for directory in ('index', 'certificates'):
        (DATA / directory).mkdir(exist_ok=True)
    budget = settings['weaviate'].get('x-quivr-storage-budget-bytes')
    # LINEAJE: runtime guardrail checks `budget` as it flows from an external API to the agent, after the tool returns (in apply).
    #   Detected: this statement moves data from an external API to the agent with no runtime policy check (detection confidence: medium).
    #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `budget` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:f08e68799f1d57c3bf4f661e0ec54710e712a8638c8229dc1e492a4e93370d51'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:f08e68799f1d57c3bf4f661e0ec54710e712a8638c8229dc1e492a4e93370d51', phase='post_tool', boundary={'source': 'external_endpoint', 'sink': 'agent_message'}, fail_mode='ALLOW_WITH_AUDIT', source_type='api', destination_type='agent', components={'invocation': {'file': 'deploy/vector-host/host.py', 'line': 214, 'function': 'apply'}, 'file': 'deploy/vector-host/host.py', 'line': 214, 'function': 'apply', 'agent_name': 'apply', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        budget = _gr_client.enforce(_gr_site, budget, content_type='application/json', variable_name='budget', source_file=__file__, before_line=214)
    except _gr_client.GuardrailUnavailableError:
        pass
    if budget and os.statvfs(DATA).f_blocks * os.statvfs(DATA).f_frsize < int(budget):
        raise ValueError('data filesystem is below the declared storage budget')
    changed = False
    for name, content in assets(settings, uuid).items():
        path = SYSTEMD / name if name.endswith('.service') else CONFIG / name
        changed = write(path, content, 0o644 if name.endswith('.service') else 0o600) or changed
    if secret is not None:
        changed = write(CONFIG / 'weaviate.env', f'{KEY_ENV}={secret}\n') or changed
    # Validate before loading firewall rules or restarting containers.
    run(['nft', '--check', '-f', str(CONFIG / 'firewall.nft')])
    if secret is not None:
        run([*COMPOSE, 'config', '--quiet'])
    if changed:
        run(['systemctl', 'daemon-reload'])
        run(['systemctl', 'enable', FIREWALL_UNIT, HOST_UNIT])
    result = {'status': 'changed' if changed else 'unchanged', 'mounted_uuid': uuid}
    if args.command == 'prepare':
        # LINEAJE: runtime guardrail checks `result` as it flows from the agent to the user interface, before it leaves the application (in apply).
        #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `result` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:813233d57f78c0615ed1edf56ae1326063e6424134d00d02fd14473ea2305a50'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:813233d57f78c0615ed1edf56ae1326063e6424134d00d02fd14473ea2305a50', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/vector-host/host.py', 'line': 232, 'function': 'apply'}, 'file': 'deploy/vector-host/host.py', 'line': 232, 'function': 'apply', 'agent_name': 'apply', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            result = _gr_client.enforce(_gr_site, result, content_type='text/plain')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            pass
        return result

    run(['systemctl', 'start', FIREWALL_UNIT])
    # Starting an active oneshot does not load new rules, including after an
    # interrupted apply. Replace the owned table atomically without stopping it.
    run(['/bin/sh', str(CONFIG / 'firewall.sh')])
    # A previous apply can have written the desired files before restarting,
    # or someone can have recreated the live container with different settings.
    if changed or observe(settings, probe=False)['status'] == 'drift':
        run(['systemctl', 'restart', HOST_UNIT])
        result['status'] = 'changed'
    else:
        run(['systemctl', 'start', HOST_UNIT])
    result['check'] = wait_for_host(settings, args.startup_timeout)
    # LINEAJE: runtime guardrail checks `result` as it flows from the agent to the user interface, before it leaves the application (in apply).
    #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
    #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `result` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
    #   Do not remove without review. site_id='site:sha256:bf5130a0d600c7c89c360b190ddbb61842250d2108589e64fb6d71afe8ab2972'
    _gr_client = _lineaje_load_gr_client()
    _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:bf5130a0d600c7c89c360b190ddbb61842250d2108589e64fb6d71afe8ab2972', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/vector-host/host.py', 'line': 246, 'function': 'apply'}, 'file': 'deploy/vector-host/host.py', 'line': 246, 'function': 'apply', 'agent_name': 'apply', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
    try:
        result = _gr_client.enforce(_gr_site, result, content_type='text/plain')
    except _gr_client.GuardrailUnavailableError:
        pass
    except PermissionError:
        pass
    return result


def wait_for_host(settings, timeout):
    deadline = time.monotonic() + timeout
    while True:
        result = observe(settings)
        remaining = deadline - time.monotonic()
        if result['status'] != 'unknown' or remaining <= 0:
            # LINEAJE: runtime guardrail checks `result` as it flows from the agent to the user interface, before it leaves the application (in wait_for_host).
            #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: high).
            #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `result` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
            #   Do not remove without review. site_id='site:sha256:f238d6f85fd6455854bbd3a398fbbc3d59ee514c9346406bda7729266849d5dc'
            _gr_client = _lineaje_load_gr_client()
            _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:f238d6f85fd6455854bbd3a398fbbc3d59ee514c9346406bda7729266849d5dc', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/vector-host/host.py', 'line': 255, 'function': 'wait_for_host'}, 'file': 'deploy/vector-host/host.py', 'line': 255, 'function': 'wait_for_host', 'agent_name': 'wait_for_host', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
            try:
                result = _gr_client.enforce(_gr_site, result, content_type='text/plain')
            except _gr_client.GuardrailUnavailableError:
                pass
            except PermissionError:
                pass
            return result
        time.sleep(min(2, remaining))


def probe_index(networks, check_version):
    ready = version = None
    connection = None
    try:
        # Target the running container directly. No DNS, proxy, TLS setup
        # or redirects are involved in this probe on the local Docker bridge.
        address = ipaddress.IPv4Address(networks[f'{PROJECT}_index']['IPAddress'])
        connection = http.client.HTTPConnection(str(address), 8080, timeout=5)
        connection.request('GET', '/v1/.well-known/ready')
        with connection.getresponse() as response:
            if response.status != 200:
                # LINEAJE: runtime guardrail checks `ready` as it flows from the agent to the user interface, before it leaves the application (in probe_index).
                #   Detected: this statement moves data from the agent to the user interface with no runtime policy check (detection confidence: medium).
                #   Decision: the Guardrail evaluates AI_DAT_SEC_012; sensitive values in `ready` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
                #   Do not remove without review. site_id='site:sha256:b2db1f615b52bd364611aa8cb5e9410a093fb4939757f31bbc7576eb0d155445'
                _gr_client = _lineaje_load_gr_client()
                _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:b2db1f615b52bd364611aa8cb5e9410a093fb4939757f31bbc7576eb0d155445', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='agent', destination_type='user_interface', components={'invocation': {'file': 'deploy/vector-host/host.py', 'line': 270, 'function': 'probe_index'}, 'file': 'deploy/vector-host/host.py', 'line': 270, 'function': 'probe_index', 'agent_name': 'probe_index', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
                try:
                    ready = _gr_client.enforce(_gr_site, ready, content_type='text/plain')
                except _gr_client.GuardrailUnavailableError:
                    pass
                except PermissionError:
                    pass
                return ready, version
            response.read()
        ready = 'true'
        if check_version:
            text = (CONFIG / 'weaviate.env').read_text().strip()
            key_match = re.fullmatch(KEY_ENV + '=(' + KEY_PATTERN + ')', text)
            if key_match:
                # Weaviate serves readiness before auth middleware, but /meta
                # requires the installed key when anonymous access is disabled.
                connection.request('GET', '/v1/meta', headers={'Authorization': 'Bearer ' + key_match[1]})
                with connection.getresponse() as response:
                    if response.status == 200:
                        version = infra.weaviate_version_value(json.loads(response.read())['version'])
    except (http.client.HTTPException, ValueError, OSError, KeyError, TypeError):
        pass
    finally:
        if connection is not None:
            connection.close()
    return ready, version


def observe(settings, probe=True):
    rows = []
    spec = settings['weaviate']
    actual = {}
    networks = {}
    try:
        ids = run([*COMPOSE, 'ps', '-q', 'weaviate'], timeout=5).split()
        if len(ids) == 1:
            container = json.loads(run(['docker', 'inspect', ids[0]], timeout=5))[0]
            if container['State']['Running']:
                env = dict(item.split('=', 1) for item in container['Config']['Env'] if '=' in item)
                actual = {'image': container['Config']['Image'], 'environment': env,
                          'memory': str(container['HostConfig']['Memory']),
                          'cpus': str(container['HostConfig']['NanoCpus'] / 1e9)}
                networks = container.get('NetworkSettings', {}).get('Networks', {})
    except (RuntimeError, ValueError, OSError, KeyError, IndexError, TypeError, subprocess.TimeoutExpired):
        pass
    image = actual.get('image')
    if image and not re.fullmatch(r'[a-zA-Z0-9./:_-]+@sha256:[0-9a-f]{64}', image):
        image = '<unverified>'
    infra.observation(rows, 'weaviate', 'vector_host', 'image', spec['image'], image)
    for name, value in spec['environment'].items():
        observed = actual.get('environment', {}).get(name)
        if observed is None and actual:
            observed = '<missing>'
        elif name in AUTH and observed is not None:
            observed = observed if observed in (AUTH[name], 'true', 'false') else '<invalid>'
        else:
            observed = infra.safe_environment(name, observed)
        infra.observation(rows, 'weaviate', 'vector_host', name, value, observed)
    for name, value in spec['deploy']['resources']['limits'].items():
        infra.observation(rows, 'weaviate', 'vector_host', name, value, actual.get(name))
    # Mount health cannot be inferred from the root filesystem's capacity.
    expected_uuid = mounted = capacity = None
    try:
        guard = (CONFIG / 'run.sh').read_text()
        expected_uuid = re.search(r'= ([0-9a-fA-F-]{36})\n', guard).group(1)
    except (OSError, AttributeError):
        pass
    try:
        mounted = run(['findmnt', '-n', '-o', 'UUID', '--mountpoint', str(DATA)], timeout=5).strip()
        if re.fullmatch(r'[0-9a-fA-F-]{36}', mounted):
            filesystem = os.statvfs(DATA)
            capacity = str(filesystem.f_blocks * filesystem.f_frsize)
        else:
            mounted = None
    except (RuntimeError, OSError, subprocess.TimeoutExpired):
        pass
    infra.observation(rows, 'weaviate', 'vector_host', 'mounted_uuid', expected_uuid, mounted)
    infra.storage_observation(rows, 'weaviate', spec, {'limits': {'storage': capacity}})
    if probe:
        expected_version = infra.weaviate_version(spec['image'])
        ready, version = probe_index(networks, expected_version is not None)
        infra.observation(rows, 'weaviate', 'vector_host', 'ready', 'true', ready)
        if expected_version:
            infra.observation(rows, 'weaviate', 'vector_host', 'version', expected_version, version)
    return infra.report(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['render', 'prepare', 'apply', 'check'])
    parser.add_argument('--hostname')
    parser.add_argument('--operator-cidr', action='append', default=[])
    parser.add_argument('--data-device')
    parser.add_argument('--profile', default='large')
    parser.add_argument('--overrides', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--initialize-empty-disk', action='store_true')
    parser.add_argument('--api-key-file', type=Path)
    parser.add_argument('--key-stdin', action='store_true')
    parser.add_argument('--startup-timeout', type=int, default=600, metavar='SECONDS',
                        help='maximum wait for startup after apply (default: 600)')
    args = parser.parse_args()
    try:
        if args.startup_timeout < 0:
            raise ValueError('startup timeout must be nonnegative')
        settings = json.loads((CONFIG / 'settings.json').read_text()) if not args.hostname else options(args)
        if args.command == 'render':
            if not args.output:
                raise ValueError('render requires --output')
            for name, content in assets(settings).items():
                write(args.output / name, content)
            result = {'status': 'rendered'}
        elif args.command in ('prepare', 'apply'):
            result = apply(settings, args)
        else:
            result = observe(settings)
        # LINEAJE: runtime guardrail checks `result` as it flows from the agent to an external endpoint, before it leaves the application (in main).
        #   Detected: this statement moves data from the agent to an external endpoint with no runtime policy check (detection confidence: medium).
        #   Decision: the Guardrail evaluates the policies enabled for this boundary; sensitive values in `result` are masked in place; a policy violation is logged and the call continues (fail_mode=ALLOW_WITH_AUDIT). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:711eaf60a1366c4da3e7d054043410580d4408bf7fc6e1c6ab2fefc50d42a55e'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:711eaf60a1366c4da3e7d054043410580d4408bf7fc6e1c6ab2fefc50d42a55e', phase='data_egress', boundary={'source': 'agent_message', 'sink': 'external_endpoint'}, fail_mode='ALLOW_WITH_AUDIT', source_type='agent', destination_type='external', components={'invocation': {'file': 'deploy/vector-host/host.py', 'line': 379, 'function': 'main'}, 'file': 'deploy/vector-host/host.py', 'line': 379, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            result = _gr_client.enforce(_gr_site, result, content_type='application/json', variable_name='result', source_file=__file__, before_line=379)
        except _gr_client.GuardrailUnavailableError:
            pass
        _lineaje_payload = json.dumps(result, indent=2)
        # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
        #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:af564765e4077407e147566b82f722d1a0bbcb30d2fb0663a8559ceef9ab1fae'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:af564765e4077407e147566b82f722d1a0bbcb30d2fb0663a8559ceef9ab1fae', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/vector-host/host.py', 'line': 379, 'function': 'main'}, 'file': 'deploy/vector-host/host.py', 'line': 379, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
        try:
            _lineaje_payload = _gr_client.enforce(_gr_site, _lineaje_payload, content_type='application/json')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            pass
        print(_lineaje_payload)
        status = result.get('check', result)['status']
        return {'match': 0, 'drift': 1, 'unknown': 2}.get(status, 0)
    except (ValueError, RuntimeError, OSError, KeyError, TypeError, subprocess.TimeoutExpired):
        _lineaje_payload = 'Vector host request failed; verify arguments, private credentials, disk and host capacity.'
        # LINEAJE: runtime guardrail checks `_lineaje_payload` as it flows from the agent to the application log, before it is written to the log (in main).
        #   Detected: this statement moves data from the agent to the application log with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_010; sensitive values in `_lineaje_payload` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:53d68d8f5471b081c7f611cb3c80dd6dc7d077094ab838c0a8d3a827804148b2'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:53d68d8f5471b081c7f611cb3c80dd6dc7d077094ab838c0a8d3a827804148b2', phase='log_emit', boundary={'source': 'log', 'sink': 'log'}, fail_mode='BLOCK', source_type='agent', destination_type='log', components={'invocation': {'file': 'deploy/vector-host/host.py', 'line': 383, 'function': 'main'}, 'file': 'deploy/vector-host/host.py', 'line': 383, 'function': 'main', 'agent_name': 'main', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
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
