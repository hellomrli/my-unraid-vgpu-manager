#!/usr/bin/python3
"""Deterministic hardware/package/network doubles, used only inside bubblewrap."""
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import shutil
import sys
import time
import xml.etree.ElementTree as ET

root = Path('/tmp/fixture')
state_file = root / 'state.json'
state = json.loads(state_file.read_text())
command = Path(sys.argv[0]).name
args = sys.argv[1:]
with (root / 'events.jsonl').open('a') as log:
    log.write(json.dumps([command, args]) + '\n')

def finish(code=0, output=''):
    state_file.write_text(json.dumps(state))
    if output:
        print(output)
    sys.exit(code)

def option(name, default=None):
    return args[args.index(name)+1] if name in args else default

def module(name):
    return Path('/sys/module') / name.replace('-', '_')

if command == 'uname':
    finish(output=state['kernel'])
if command == 'curl':
    url = next((v for v in reversed(args) if v.startswith('https://')), '')
    out = option('--output', option('-o'))
    if state.get('offline'):
        print('curl: (22) simulated HTTP failure', file=sys.stderr)
        finish(22)
    if '/-/client-token' in url:
        payload = state.get('license_token', 'new-client-configuration-token').encode()
    elif 'api.github.com' in url:
        match = re.search(r'/repos/hellomrli/(.+)/releases/tags/(.+)$', url)
        key = '|'.join(match.groups()) if match else ''
        if state.get('rate_limited'):
            headers = option('--dump-header')
            if headers:
                Path(headers).write_bytes(b'HTTP/2 403\r\nX-RateLimit-Remaining: 0\r\n\r\n')
            print('curl: (22) simulated rate limit', file=sys.stderr)
            finish(22)
        if state.get('hang_metadata'):
            # Deliberately ignore curl's own timeout and graceful termination.
            # The web deadline must kill this descendant and release its lock.
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            time.sleep(120)
        delay = state.get('metadata_delays', {}).get(key, 0)
        limit = float(option('--max-time', '120'))
        if delay:
            time.sleep(min(delay, limit))
            if delay >= limit:
                print('curl: (28) simulated metadata timeout', file=sys.stderr)
                finish(28)
        names = state.get('releases', {}).get(key)
        if names is None:
            print('curl: (22) simulated 404: no release for kernel', file=sys.stderr)
            finish(22)
        payload = json.dumps({'assets': [{'name': n, 'digest': state.get('asset_digests', {}).get(n)} for n in names]}).encode()
    else:
        filename = url.rsplit('/', 1)[-1]
        remote = root / 'remote' / filename
        if not remote.is_file():
            finish(22, 'simulated 404: missing asset')
        payload = remote.read_bytes()
    if out:
        Path(out).write_bytes(payload)
    else:
        sys.stdout.buffer.write(payload)
    finish()
if command == 'upgradepkg':
    if state.get('fail_install'):
        finish(1, 'simulated package installation failure')
    package = args[-1].split('%')[-1]
    name = Path(package).name.removesuffix('.txz')
    prefix = ('nvidia-' if name.startswith('nvidia-') else
              'my-unraid-vgpu-manager-' if name.startswith('my-unraid-vgpu-manager-') else
              'xe-sriov-' if name.startswith('xe-sriov-') else 'i915-sriov-')
    if '%' in args[-1]:
        previous = args[-1].split('%',1)[0]
        for db in ('/var/log/packages','/var/lib/pkgtools/packages'):
            (Path(db)/previous).unlink(missing_ok=True)
    for old in Path('/var/log/packages').glob(prefix + '*'):
        old.unlink()
    (Path('/var/log/packages') / name).write_text('installed\n')
    if prefix == 'nvidia-': state['nvidia_disk_version'] = name.split('-')[1]
    elif prefix == 'i915-sriov-': state['intel_disk_version'] = name.removeprefix(prefix).split('-')[0]
    elif prefix == 'xe-sriov-': state['xe_disk_version'] = name.removeprefix(prefix).split('-')[0]
    finish()
if command == 'removepkg':
    (Path('/var/log/packages') / args[-1]).unlink(missing_ok=True)
    finish()
if command == 'modinfo':
    driver = args[-1]
    version = state.get('nvidia_disk_version' if driver == 'nvidia' else 'xe_disk_version' if driver == 'xe' else 'intel_disk_version', '')
    if '-p' in args:
        supported = state.get('ccs_supported_'+driver,state.get('ccs_supported'))
        finish(output='max_vfs: Maximum VFs' + ('\nxelp_enable_ccs: Enable CCS' if supported else ''))
    finish(0 if version else 1, version)
if command in ('modprobe', 'rmmod'):
    removing = '-r' in args or command == 'rmmod'
    names = [a for a in args if not a.startswith('-') and '=' not in a]
    for name in names:
        target = module(name)
        if removing:
            transient = state.get('unload_busy_attempts', {})
            if transient.get(name, 0) > 0:
                transient[name] -= 1
                finish(1, 'simulated module reference')
            if state.get('module_busy') and name in ('nvidia', 'i915', 'xe'):
                finish(1, 'simulated module is in use')
            if target.exists(): shutil.rmtree(target)
            if name in ('i915','xe'):
                for dev in Path('/sys/bus/pci/devices').iterdir():
                    link = dev/'driver'
                    if link.is_symlink() and link.resolve().name == name: link.unlink()
        else:
            if name in state.get('fail_modprobe', []): finish(1, 'simulated module load failure')
            target.mkdir(parents=True, exist_ok=True)
            if name == 'nvidia': (target / 'version').write_text(state.get('load_version_override') or state.get('nvidia_disk_version', '535.309.01'))
            if name in ('i915','xe'):
                (target / 'parameters').mkdir(exist_ok=True)
                max_vfs = next((a.split('=', 1)[1] for a in args if a.startswith('max_vfs=')), None)
                (target / 'parameters/max_vfs').write_text(max_vfs if max_vfs is not None else '7')
                (target / 'version').write_text(state.get('load_version_override') or state.get('xe_disk_version' if name == 'xe' else 'intel_disk_version','mock-sriov'))
                for dev in sorted(Path('/sys/bus/pci/devices').iterdir()):
                    if not (dev/'sriov_totalvfs').exists() or (dev/'driver').is_symlink(): continue
                    if max_vfs is not None and max_vfs.isdigit():
                        hw_total = int(state.setdefault('hw_totalvfs', {}).setdefault(dev.name, (dev/'sriov_totalvfs').read_text().strip() or '7'))
                        (dev/'sriov_totalvfs').write_text(str(min(int(max_vfs), hw_total)))
                    Path('/sys/bus/pci/drivers',name).mkdir(exist_ok=True)
                    (dev/'driver').symlink_to('../../drivers/'+name)
                    break
    finish()
if command == 'lsmod':
    finish(output='\n'.join(p.name + ' 123 0' for p in Path('/sys/module').iterdir()))
if command == 'pgrep':
    finish(0 if args[-1] in state.get('processes', []) else 1, '123' if args[-1] in state.get('processes', []) else '')
if command == 'killall':
    state['processes'] = [p for p in state.get('processes', []) if p not in args]
    finish()
if command in ('nvidia-vgpud', 'nvidia-vgpu-mgr', 'nvidia-gridd'):
    state.setdefault('processes', []).append(command)
    state.setdefault('daemon_streams', {})[command] = {
        str(fd): os.readlink(f'/proc/self/fd/{fd}') if Path(f'/proc/self/fd/{fd}').exists() else 'closed'
        for fd in (0, 1, 2, 9)}
    finish()
if command == 'fuser':
    clients = state.get('node_clients', {})
    matches = [path for path in args if path in clients]
    finish(0 if matches or state.get('vf_busy') else 1,
           '\n'.join(f'{path}: {clients[path]}' for path in matches) if '-v' in args else '')
if command == 'lspci':
    finish(output=state.get('gpu_name', '0000:01:00.0 VGA compatible controller: NVIDIA Tesla P4'))
if command == 'virsh':
    vms = state.get('vms', {})
    if args[0] == 'list':
        finish(output='\n'.join(name for name, vm in vms.items() if '--all' in args or vm.get('state') in ('running', 'paused')))
    name = option('--domain', args[1] if len(args) > 1 else '')
    if name not in vms: finish(1, 'domain not found')
    vm = vms[name]
    if args[0] == 'shutdown':
        if state.get('fail_shutdown'): finish(1, 'shutdown rejected')
        vm['state'] = 'shut off'
        finish()
    if args[0] == 'domstate': finish(output=vm.get('state', 'shut off'))
    if args[0] == 'dumpxml':
        finish(output=vm.get('inactive' if '--inactive' in args else 'active', vm.get('inactive', '<domain><devices/></domain>')))
    if args[0] in ('attach-device', 'detach-device'):
        device = ET.parse(option('--file')).getroot()
        uuid = device.find('source/address').attrib['uuid']
        document = ET.fromstring(vm.get('inactive', '<domain><devices/></domain>'))
        devices = document.find('devices')
        if args[0] == 'attach-device': devices.append(device)
        else:
            for old in list(devices):
                address = old.find('source/address')
                if address is not None and address.get('uuid') == uuid: devices.remove(old)
        vm['inactive'] = ET.tostring(document, encoding='unicode')
        finish()
    finish(1)
if command == 'docker':
    containers = state.get('containers', {})
    if args[0] == 'ps':
        if state.get('fail_docker'): finish(1, 'Docker unavailable')
        finish(output='\n'.join(k for k, v in containers.items() if v.get('State', {}).get('Running', False)))
    target = containers.get(args[-1])
    if target is None: finish(1, 'No such container')
    if args[0] == 'inspect':
        if '--format' in args: finish(output='true' if target['State']['Running'] else 'false')
        finish(output=json.dumps([target]))
    if args[0] == 'stop':
        if state.get('fail_docker_stop'): finish(1, 'stop failed')
        target['State']['Running'] = False
        finish()
    finish(1)
if command == 'mdevctl':
    uuid = option('-u')
    if args[0] == 'define':
        if state.get('fail_define'): finish(1, 'define failed')
        state.setdefault('definitions', {})[uuid] = [option('-p'), option('--type')]
    if args[0] == 'start':
        if state.get('fail_start'): finish(1, 'start failed')
        (Path('/sys/bus/mdev/devices') / uuid).mkdir(parents=True, exist_ok=True)
    if args[0] == 'stop':
        if state.get('fail_stop'): finish(1, 'device is busy')
        target = Path('/sys/bus/mdev/devices') / uuid
        if target.exists(): target.rmdir()
    if args[0] == 'undefine': state.setdefault('definitions', {}).pop(uuid, None)
    finish()
if command == 'crontab':
    tab = root / 'crontab'
    if args == ['-l']: finish(0 if tab.exists() else 1, tab.read_text() if tab.exists() else '')
    tab.write_text(sys.stdin.read() if args == ['-'] else Path(args[0]).read_text())
    finish()
if command in ('logger', 'notify', 'depmod', 'sleep', 'sync', 'nvidia-modprobe'):
    finish()
finish(1, 'unimplemented test command: ' + command)
