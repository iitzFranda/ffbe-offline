"""Exercise the actual Java stream reader with archives from the desktop packer."""

import hashlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

import build_offline_bundle as bundle


READER = Path(__file__).resolve().parents[1] / 'memorial/android/src/main/java/com/exvius/local/OfflineBundle.java'
DRIVER = """
package com.exvius.local;

import java.io.File;
import java.io.FileInputStream;
import java.nio.file.Files;

public class ImportDriver {
    public static void main(String[] args) throws Exception {
        File temp = new File(args[1], "offline-import.part");
        try (OfflineBundle bundle = new OfflineBundle(new FileInputStream(args[0]), 54, temp)) {
            for (int i = 2; i < args.length; i += 4) {
                File pack = bundle.stage(args[i], Long.parseLong(args[i+1]), args[i+2],
                    Boolean.parseBoolean(args[i+3]), bytes -> {});
                if (pack != null) Files.copy(pack.toPath(), new File(args[1], args[i]).toPath());
            }
            bundle.finish();
        }
    }
}
"""


class BundleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.build.cleanup)
        cls.java = 'java'
        javac = 'javac'
        if os.environ.get('JAVA_HOME'):
            bin_dir = Path(os.environ['JAVA_HOME']) / 'bin'
            cls.java = str(bin_dir / 'java')
            javac = str(bin_dir / 'javac')
        driver = Path(cls.build.name) / 'ImportDriver.java'
        driver.write_text(DRIVER, encoding='utf-8')
        subprocess.run([javac, '-encoding', 'UTF-8', '-d', cls.build.name, READER, driver], check=True)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.output = self.root / 'full.zip'
        self.packs = []
        for name in ('data-001', 'content-r54'):
            stream = io.BytesIO()
            with zipfile.ZipFile(stream, 'w') as z:
                z.writestr('native/en/example.dat', name.encode() * 40000)
            raw = stream.getvalue()
            (self.root / (name + '.zip')).write_bytes(raw)
            self.packs.append(dict(id=name, size=len(raw), unpackedSize=40000 * len(name),
                                   sha256=hashlib.sha256(raw).hexdigest(),
                                   url=f'https://github.com/Elvlin/exvius-offline/releases/download/v1/{name}.zip'))
        self.manifest = dict(schema=1, revision=54, packs=self.packs)
        self.base = dict(schema=1, revision=50, packs=self.packs[:1])

    def run_reader(self, skip=0, ok=True):
        args = [self.java, '-cp', self.build.name, 'com.exvius.local.ImportDriver', self.output, self.root]
        for i, pack in enumerate(self.packs):
            args.extend([pack['id'], str(pack['size']), pack['sha256'], str(i < skip)])
        result = subprocess.run(args, capture_output=True)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        self.assertFalse((self.root / 'offline-import.part').exists())

    def test_full_and_private_file_exclusion(self):
        (self.root / 'campaign.json').write_bytes(b'private save')
        (self.root / 'unrelated.zip').write_bytes(b'private archive')
        bundle.build(self.root, self.output, 54, bundle.select_packs(self.manifest))
        bundle.verify(self.output, 54, self.packs)
        self.run_reader()
        for pack in self.packs:
            self.assertEqual((self.root / pack['id']).read_bytes(),
                             (self.root / (pack['id'] + '.zip')).read_bytes())

    def test_resumed_full_import(self):
        bundle.build(self.root, self.output, 54, self.packs)
        self.run_reader(skip=1)
        self.assertFalse((self.root / 'data-001').exists())
        self.assertTrue((self.root / 'content-r54').exists())

    def test_patch_requires_matching_base(self):
        delta = bundle.select_packs(self.manifest, self.base)
        bundle.build(self.root, self.output, 54, delta)
        self.run_reader(ok=False)
        self.run_reader(skip=1)
        self.assertFalse((self.root / 'data-001').exists())
        self.assertTrue((self.root / 'content-r54').exists())
        with self.assertRaises(ValueError):
            bundle.select_packs(self.manifest, dict(self.base, packs=self.packs[1:]))

    def test_corrupt_input_preserves_existing_bundle(self):
        self.output.write_bytes(b'previous build')
        (self.root / 'data-001.zip').write_bytes(b'x' * self.packs[0]['size'])
        with self.assertRaises(ValueError):
            bundle.build(self.root, self.output, 54, self.packs)
        self.assertEqual(self.output.read_bytes(), b'previous build')

    def test_reuse_earlier_archive_without_unpacking_or_downloading(self):
        previous = self.root / 'old.zip'
        bundle.build(self.root, previous, 50, self.packs[:1])
        (self.root / 'data-001.zip').unlink()
        bundle.build(self.root, self.output, 54, self.packs, reuse=previous)
        bundle.verify(self.output, 54, self.packs)
        self.run_reader()
        self.assertFalse((self.root / 'data-001.zip').exists())
        with self.assertRaises(ValueError):
            bundle.build(self.root, previous, 54, self.packs, reuse=previous)
        bundle.verify(previous, 50, self.packs[:1])

    def test_reuse_checks_new_manifest_and_preserves_previous_output(self):
        previous = self.root / 'old.zip'
        bundle.build(self.root, previous, 50, self.packs[:1])
        (self.root / 'data-001.zip').unlink()
        self.packs[0]['sha256'] = '0' * 64
        self.output.write_bytes(b'good output')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            bundle.build(self.root, self.output, 54, self.packs, reuse=previous)
        self.assertEqual(self.output.read_bytes(), b'good output')

    def test_reject_unexpected_reusable_entry(self):
        previous = self.root / 'old.zip'
        with zipfile.ZipFile(previous, 'w') as z:
            z.writestr('r54/../campaign.json', b'not a pack')
        with self.assertRaises(ValueError):
            bundle.build(self.root, self.output, 54, self.packs, reuse=previous)

    def test_reject_wrong_revision_and_unsafe_producer_inputs(self):
        bundle.build(self.root, self.output, 50, self.packs)
        self.run_reader(ok=False)
        for change in [dict(id='../save'), dict(url='https://example.com/foreign.zip')]:
            with self.assertRaises(ValueError):
                bundle.select_packs(dict(self.manifest, packs=[dict(self.packs[0], **change)]))

    def test_untrusted_archives_never_supply_an_unverified_pack(self):
        original = (self.root / 'data-001.zip').read_bytes()
        for name, data, mode in [('r54/data-001.zip', b'x' * len(original), zipfile.ZIP_STORED),
                                 ('r54/data-001.zip', original[:-1], zipfile.ZIP_STORED),
                                 ('r54/data-001.zip', original, zipfile.ZIP_DEFLATED),
                                 ('r54/../campaign.json', original, zipfile.ZIP_STORED)]:
            with zipfile.ZipFile(self.output, 'w') as z:
                z.writestr(name, data, compress_type=mode)
                z.writestr('r54/content-r54.zip', (self.root / 'content-r54.zip').read_bytes())
            with self.assertRaises(ValueError):
                bundle.verify(self.output, 54, self.packs)
            self.run_reader(ok=False)
            self.assertFalse((self.root / 'data-001').exists())
            self.assertFalse((self.root / 'campaign.json').exists())

    def test_trailing_entry_rejected_before_install_commit(self):
        bundle.build(self.root, self.output, 54, self.packs)
        with zipfile.ZipFile(self.output, 'a') as z:
            z.writestr('unexpected', b'')
        self.run_reader(ok=False)
        self.assertFalse((self.root / 'unexpected').exists())


if __name__ == '__main__':
    unittest.main()
