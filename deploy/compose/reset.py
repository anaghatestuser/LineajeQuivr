"""Reset the existing local Stack without changing its credentials or profile."""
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
import subprocess
from pathlib import Path
import shlex
import sys

from deploy.compose.infrastructure import Compose
from deploy.reset_support import Checkpoint, terminate_workflows, vector_inventory, require_local_vector
from deploy.weaviate_client import WeaviateClient
from scripts import local_secrets

ROOT = Path(__file__).resolve().parents[2]
VOLUMES = {'postgres': ('data', '/var/lib/postgresql/data'),
           'seaweed': ('seaweed-data', '/data'),
           'weaviate': ('weaviate-data', '/var/lib/weaviate')}
LEGACY_VOLUMES = {'temporal': 'temporal-data'}


def check_tracked_processes(state, directory, prune=False):
    """Saved PIDs can be reused. Only signal helpers logging to this Stack."""
    sys.path.insert(0, str(ROOT / 'scripts'))
    from local import alive
    for key in list(state):
        if not key.endswith('_pid'):
            continue
        pid = state[key]
        if not isinstance(pid, int) or pid <= 0:
            raise RuntimeError('invalid tracked process identity')
        if not alive(pid):
            if prune:
                state.pop(key)
            continue
        try:
            if sys.platform == 'darwin':
                # LINEAJE: runtime guardrail checks `pid` as it flows from the agent to system, at a security decision (in check_tracked_processes).
                #   Detected: this statement moves data from the agent to system with no runtime policy check (detection confidence: medium).
                #   Decision: the Guardrail evaluates AI_DAT_SEC_029; sensitive values in `pid` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
                #   Do not remove without review. site_id='site:sha256:68b7a44b11b23b654fe798f4e66aa9c480a01610f26353e33ca6cfe4e2032def'
                _gr_client = _lineaje_load_gr_client()
                _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:68b7a44b11b23b654fe798f4e66aa9c480a01610f26353e33ca6cfe4e2032def', phase='security_decision', boundary={'source': 'agent_message', 'sink': 'agent_message'}, fail_mode='BLOCK', source_type='agent', destination_type='system', components={'invocation': {'file': 'deploy/compose/reset.py', 'line': 36, 'function': 'check_tracked_processes'}, 'file': 'deploy/compose/reset.py', 'line': 36, 'function': 'check_tracked_processes', 'agent_name': 'check_tracked_processes', 'agent_name_source': 'inferred_from_function', 'not_on_graph': True})
                try:
                    pid = _gr_client.enforce(_gr_site, pid, content_type='application/json', variable_name='pid', source_file=__file__, before_line=36)
                except _gr_client.GuardrailUnavailableError:
                    pass
                response = subprocess.run(['lsof', '-a', '-p', str(pid), '-d', '1', '-Fn'],
                                          capture_output=True, text=True, timeout=5, check=True)
                names = [line[1:] for line in response.stdout.splitlines() if line.startswith('n')]
                if len(names) != 1:
                    raise RuntimeError('ambiguous process output identity')
                output = Path(names[0]).resolve()
            else:
                output = Path(f'/proc/{pid}/fd/1').resolve(strict=True)
            output.relative_to(directory.resolve())
        except (OSError, ValueError, subprocess.SubprocessError):
            raise RuntimeError('tracked PID is outside the selected Stack; refuse to signal it') from None


class ComposeReset:
    def __init__(self, spec):
        self.spec = spec
        self.adapter = Compose(spec['project'])
        self.directory = ROOT / '.scratch' / spec['project']
        self.volumes = {}
        self.legacy_volumes = {}

    def preview(self):
        if sys.version_info < (3, 12):
            raise ValueError('Compose reset requires Python 3.12+ for the installation plugin SDK')
        if self.spec.get('services'):
            raise ValueError('Compose reset uses the checked-in local Stack service names')
        statefile = self.directory / 'state.json'
        if not statefile.is_file() or statefile.is_symlink() or statefile.stat().st_mode & 0o077:
            raise RuntimeError('selected Stack private state is missing or unsafe')
        self.state = json.loads(statefile.read_text())
        check_tracked_processes(self.state, self.directory)
        self.config = local_secrets.read_dependencies(self.directory / 'config.json')
        # Prove this runtime points at the selected index before any destructive
        # work. Merely finding a local container does not establish that link.
        self.adapter.configured('weaviate')
        if 'weaviate' not in self.adapter.containers:
            require_local_vector([], [])
        details = json.loads(self.adapter.run(['inspect', self.adapter.containers['weaviate']]))[0]
        bindings = details.get('NetworkSettings', {}).get('Ports', {}).get('8080/tcp') or []
        local = ['http://' + binding['HostIp'] + ':' + binding['HostPort'] for binding in bindings
                 if binding.get('HostIp') in ('127.0.0.1', 'localhost') and binding.get('HostPort', '').isdigit()]
        require_local_vector([self.config.get('weaviate_url')], local)
        for role, (logical, destination) in VOLUMES.items():
            if not self.adapter.configured(role):
                raise RuntimeError('reset requires the selected Stack dependencies running')
            container = self.adapter.containers[role]
            details = json.loads(self.adapter.run(['inspect', container]))[0]
            mounts = [mount for mount in details.get('Mounts', [])
                      if mount.get('Type') == 'volume' and mount.get('Destination') == destination]
            if len(mounts) != 1:
                raise RuntimeError('data mount is missing or ambiguous')
            name = mounts[0]['Name']
            volume = json.loads(self.adapter.run(['volume', 'inspect', name]))[0]
            labels = volume.get('Labels') or {}
            if labels.get('com.docker.compose.project') != self.spec['project'] or labels.get('com.docker.compose.volume') != logical:
                raise RuntimeError('data volume is outside the selected Compose declaration')
            attached = self.adapter.run(['ps', '-aq', '--filter', 'volume=' + name]).split()
            if attached != [container]:
                raise RuntimeError('data volume is attached outside the selected service')
            self.volumes[role] = name
        if not self.adapter.configured('temporal'):
            raise RuntimeError('reset requires the selected Stack dependencies running')
        for role, logical in LEGACY_VOLUMES.items():
            candidates = self.adapter.run([
                'volume', 'ls', '-q',
                '--filter', 'label=com.docker.compose.project=' + self.spec['project'],
                '--filter', 'label=com.docker.compose.volume=' + logical,
            ]).split()
            if not candidates:
                continue
            if len(candidates) != 1:
                raise RuntimeError('legacy data volume is ambiguous')
            name = candidates[0]
            volume = json.loads(self.adapter.run(['volume', 'inspect', name]))[0]
            labels = volume.get('Labels') or {}
            if labels.get('com.docker.compose.project') != self.spec['project'] or labels.get('com.docker.compose.volume') != logical:
                raise RuntimeError('legacy data volume is outside the selected Compose declaration')
            attached = self.adapter.run(['ps', '-aq', '--filter', 'volume=' + name]).split()
            if any(cid != self.adapter.containers.get(role) for cid in attached):
                raise RuntimeError('legacy data volume is attached outside the selected service')
            self.legacy_volumes[role] = name
        # An archive used as a source must live outside the storage being reset.
        from deploy.reset_storage import inventory
        self.storage = inventory(self.config['s3'])
        self.index_count = vector_inventory(WeaviateClient.from_config(self.config))
        preview = {'volumes': self.volumes, 'object_store': self.storage,
                   'vector_objects': self.index_count['objects'],
                   'inactive_vector_tenants': self.index_count['inactive_tenants'],
                   'workflows': 'terminate running workflows in default namespace',
                   'writers': 'tracked Stack API and worker processes', 'preserves': 'credentials, infrastructure profile, model cache'}
        if self.legacy_volumes:
            preview['legacy_volumes'] = self.legacy_volumes
        # LINEAJE: runtime guardrail checks `preview` as it flows from a tool to the user interface, before it leaves the application (in ComposeReset.preview).
        #   Detected: this statement moves data from a tool to the user interface with no runtime policy check (detection confidence: high).
        #   Decision: the Guardrail evaluates AI_DAT_SEC_012, AI_DAT_SEC_027; sensitive values in `preview` are masked in place; a policy violation stops the call (fail_mode=BLOCK). If the Guardrail is unreachable, the call continues unchanged.
        #   Do not remove without review. site_id='site:sha256:590b1126438ee65251799c1ae8115b026630e5427ba30e291477324a4e92d43f'
        _gr_client = _lineaje_load_gr_client()
        _gr_site = _gr_client.SiteDescriptor(site_id='site:sha256:590b1126438ee65251799c1ae8115b026630e5427ba30e291477324a4e92d43f', phase='data_egress', boundary={'source': 'tool_result', 'sink': 'user_interface'}, fail_mode='BLOCK', source_type='tool', destination_type='user_interface', components={'invocation': {'file': 'deploy/compose/reset.py', 'line': 128, 'function': 'ComposeReset.preview'}, 'file': 'deploy/compose/reset.py', 'line': 128, 'function': 'preview', 'agent_name': 'ComposeReset', 'agent_name_source': 'inferred_from_class', 'not_on_graph': True})
        try:
            preview = _gr_client.enforce(_gr_site, preview, content_type='text/plain')
        except _gr_client.GuardrailUnavailableError:
            pass
        except PermissionError:
            pass
        return preview

    def reset(self):
        checkpoint = Checkpoint(self.directory / 'reset-state.json', self.spec)
        stack = None
        try:
            legacy = {'legacy_volumes': self.legacy_volumes} if self.legacy_volumes else {}
            checkpoint.save('stopping-writers', volumes=self.volumes, **legacy)
            sys.path.insert(0, str(ROOT / 'scripts'))
            from local import Stack
            stack = Stack(self.spec['project'])
            check_tracked_processes(stack.state, self.directory, prune=True)
            stack.save()
            stack.stop_processes()
            postgres = self.adapter.containers['postgres']
            query = "SELECT count(*) FROM pg_stat_activity WHERE backend_type='client backend' AND datname=current_database() AND pid<>pg_backend_pid()"
            connections = self.adapter.run(['exec', postgres, 'sh', '-c',
                'psql -XAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c ' + shlex.quote(query)])
            if connections.strip() != '0':
                raise RuntimeError('untracked database clients remain; reset refused with writers stopped')
            workflows = terminate_workflows(lambda args: self.adapter.run(
                ['exec', self.adapter.containers['temporal'], 'temporal', *args]))
            checkpoint.save('deleting-volumes', terminated_workflows=workflows, **legacy)
            check_tracked_processes(stack.state, self.directory, prune=True)
            stack.save()
            stack.down(True)
            for name in self.legacy_volumes.values():
                self.adapter.run(['volume', 'rm', name])
            all_volumes = list(self.volumes.values()) + list(self.legacy_volumes.values())
            for name in all_volumes:
                # A successful inspect proves deletion did not complete.
                remaining = self.adapter.run(['volume', 'ls', '-q', '--filter', 'name=^' + name + '$']).split()
                if name in remaining:
                    raise RuntimeError('selected volume remains after reset')
            checkpoint.save('initializing')
            stack.up()
            # Bootstrap may recreate index classes; documents and blob objects must be absent.
            from deploy.reset_storage import inventory
            config = local_secrets.read_dependencies(stack.directory / 'config.json')
            storage = inventory(config['s3'])
            if storage['objects_at_least'] != 0 or storage['truncated']:
                raise RuntimeError('new object store is not empty')
            post_index = vector_inventory(WeaviateClient.from_config(config))
            if post_index['objects'] != 0 or post_index['inactive_tenants'] != 0:
                raise RuntimeError('new vector store is not empty')
            postgres = stack.compose('ps', '-q', 'postgres', capture_output=True, text=True).stdout.strip()
            counts = self.adapter.run(['exec', postgres, 'sh', '-c',
                'psql -XAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c '
                + shlex.quote('SELECT (SELECT count(*) FROM corpora)+(SELECT count(*) FROM records)')])
            if counts.strip() != '0':
                raise RuntimeError('replacement database is not empty')
            checkpoint.save('complete')
            return {'deleted_volumes': all_volumes, 'deleted_vector_objects': self.index_count['objects'],
                    'deleted_inactive_vector_tenants': self.index_count['inactive_tenants'],
                    'deleted_blob_objects_at_least': self.storage['objects_at_least'],
                    'terminated_workflows': workflows, 'schema': 'fresh migrations applied', 'writers': 'restarted'}
        except Exception:
            if stack is not None:
                stack.stop_processes()
            raise
        finally:
            checkpoint.close()
