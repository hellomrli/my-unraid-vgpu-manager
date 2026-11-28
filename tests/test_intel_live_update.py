import unittest

from sandbox import Sandbox


class IntelLiveUpdate(unittest.TestCase):
    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.close)
        self.pf = self.box.gpu('intel', pci='0000:00:02.0')
        self.old = self.box.package('i915', version='2026.10.23')
        self.new = self.box.package('i915', version='2026.11.26', remote=True)
        self.box.installed(self.old)
        self.box.settings(intel_installed='true', intel_package=self.old, intel_vf_number='1')
        result = self.box.rc('intel_load')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.box.read_state()
        self.module = self.box.root / 'sys/module/i915'
        self.start = len(self.box.events())

    def update(self, **state):
        self.box.state.update(state)
        self.box.write_state()
        return self.box.helper('exec.sh', 'update_intel')

    def events(self):
        return self.box.events()[self.start:]

    def render_node(self, name, pci):
        node = self.box.root / 'sys/class/drm' / name
        node.mkdir(parents=True)
        (node / 'device').symlink_to('/sys/bus/pci/devices/' + pci)

    def test_delayed_release_loads_verified_build_without_reboot(self):
        self.render_node('renderD128', self.pf.name)
        (self.box.root / 'var/run/docker.sock').touch()
        containers = {'jellyfin': {'Name': '/Jellyfin', 'State': {'Running': True},
                                   'HostConfig': {'Devices': [{'PathOnHost': '/dev/dri'}]}}}
        result = self.update(unload_busy_attempts={'i915': 2, 'intel_sriov_compat': 1}, containers=containers)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('已在线生效', result.stdout)
        self.assertFalse(self.box.read_state()['containers']['jellyfin']['State']['Running'])
        events = self.events()
        stop = next(index for index, event in enumerate(events) if event[0] == 'docker' and event[1][0] == 'stop')
        remove = ['modprobe', ['-r', 'i915']]
        shim = ['modprobe', ['-r', 'intel_sriov_compat']]
        self.assertEqual(events.count(remove), 3)
        self.assertEqual(events.count(shim), 2)
        self.assertLess(stop, events.index(remove))
        install = next(index for index, event in enumerate(events) if event[0] == 'upgradepkg')
        self.assertLess(max(index for index, event in enumerate(events) if event == shim), install)
        self.assertEqual((self.module / 'version').read_text(), '2026.11.26')
        self.assertEqual(self.box.read_settings()['intel_package'], self.new)
        self.assertEqual((self.pf / 'sriov_numvfs').read_text().strip(), '1')

    def test_persistent_reference_restores_live_count_not_saved_count(self):
        self.box.settings(intel_vf_number='3')
        (self.module / 'refcnt').write_text('1')
        (self.module / 'holders/other_module').mkdir(parents=True)
        result = self.update(module_busy=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('other_module', result.stdout)
        self.assertFalse(self.box.events('upgradepkg'))
        self.assertEqual(self.box.read_settings()['intel_package'], self.old)
        self.assertEqual(self.box.read_settings()['intel_vf_number'], '3')
        self.assertEqual((self.pf / 'sriov_numvfs').read_text().strip(), '1')

    def test_busy_shim_reloads_old_driver_before_returning_failure(self):
        self.box.settings(intel_vf_number='3')
        result = self.update(unload_busy_attempts={'intel_sriov_compat': 100})
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.box.events('upgradepkg'))
        self.assertEqual((self.module / 'version').read_text(), '2026.10.23')
        self.assertEqual((self.pf / 'sriov_numvfs').read_text().strip(), '1')

    def test_host_drm_client_reported_before_touching_vfs(self):
        self.render_node('renderD128', self.pf.name)
        self.render_node('renderD129', '0000:08:00.0')
        self.box.settings(intel_vf_number='3')
        result = self.update(node_clients={'/dev/dri/renderD128': '1200 ffmpeg', '/dev/dri/renderD129': '3000 unrelated'})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('1200 ffmpeg', result.stdout)
        self.assertNotIn('3000 unrelated', result.stdout)
        self.assertFalse(any(event[0] in ('modprobe', 'upgradepkg') for event in self.events()))
        self.assertEqual((self.pf / 'sriov_numvfs').read_text().strip(), '1')

    def test_busy_vfio_cdev_prevents_unload(self):
        (self.pf.parent / '0000:00:02.1/vfio-dev/vfio7').mkdir(parents=True)
        result = self.update(node_clients={'/dev/vfio/devices/vfio7': '2345 qemu'})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('2345 qemu', result.stdout)
        self.assertFalse(any(event[0] in ('modprobe', 'upgradepkg') for event in self.events()))

    def test_second_bound_gpu_is_rejected_before_workload_discovery(self):
        other = self.box.gpu('intel', pci='0000:04:00.0')
        driver = self.box.root / 'sys/bus/pci/drivers/i915'
        (driver / other.name).symlink_to('../../devices/' + other.name)
        (self.box.root / 'var/run/docker.sock').touch()
        result = self.update()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('another GPU', result.stdout)
        self.assertFalse(any(event[0] in ('docker', 'modprobe', 'upgradepkg') for event in self.events()))

    def test_unmanaged_vf_binding_is_left_unchanged(self):
        binding = self.pf.parent / '0000:00:02.1/driver'
        binding.unlink()
        binding.symlink_to('../../drivers/i915')
        (self.box.root / 'var/run/docker.sock').touch()
        result = self.update()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('0000:00:02.1', result.stdout)
        self.assertFalse(any(event[0] in ('docker', 'modprobe', 'upgradepkg') for event in self.events()))
        self.assertEqual(binding.resolve().name, 'i915')

    def test_new_package_on_disk_is_not_confused_with_live_version(self):
        self.box.installed(self.new)
        result = self.update()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(['modprobe', ['-r', 'i915']], self.events())
        self.assertFalse(self.box.events('upgradepkg'))
        self.assertEqual((self.module / 'version').read_text(), '2026.11.26')
        self.start = len(self.box.events())
        (self.box.root / 'var/run/docker.sock').touch()
        result = self.update()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(any(event[0] in ('docker', 'modprobe', 'upgradepkg') for event in self.events()))

    def test_activation_mismatch_is_not_reported_as_success(self):
        result = self.update(load_version_override='old-runtime')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('未能确认新模块已生效', result.stdout)
        self.assertNotIn('已在线生效', result.stdout)
        self.assertTrue(next(self.box.root.glob('boot/config/plugins/*/packages/*/' + self.old)).is_file())
