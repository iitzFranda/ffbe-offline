"""Cross-check editor deltas against file-mode output, using only generated test data."""

import ast
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from zipfile import ZipFile

from editor_link import AUTHORITY, EDITOR_PACKAGE, PROVIDER, editor_manifest, editor_tables


HERE = Path(__file__).resolve().parent
LOCAL = HERE.parent / 'memorial/android/src/main/java/com/exvius/local'
EDITOR = HERE.parents[2] / 'ffbe-save-editor'
CHECK = EDITOR / 'build/check-020'
JAR = Path(os.getenv('ANDROID_JSON_JAR', EDITOR / 'build/release-010/android-json.jar')).resolve()
CATALOG = EDITOR / 'build/r54-catalog.zip'
UNIT_TABLE = Path(os.getenv('FFBE_R54_UNITS', HERE.parents[2] /
                  'local-assets/offline/r54/development/zh-units/verified-inputs/F_UNIT_MST.ndjson'))


def server_constant(script, name):
    tree = ast.parse((HERE.parent / 'server' / script).read_text('utf-8'))
    return next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == name for target in node.targets))


class LinkTests(unittest.TestCase):
    @unittest.skipUnless(UNIT_TABLE.is_file() and (CHECK / 'material-rates.tsv').is_file(),
                         'Generate editor test fixtures and provide the r54 unit master')
    def test_enhancement_rates(self):
        tokens = server_constant('exvius_actions_shops.py', 'POINT_TOKENS')
        bonus = server_constant('player_state.py', 'MIX_RARITY_BONUS')
        rates = [line.split('\t') for line in (CHECK / 'material-rates.tsv').read_text('utf-8').splitlines()]
        self.assertEqual(len(rates), 37)
        self.assertEqual(len({unit for _, unit, _ in rates}), 37)
        self.assertEqual({token for token, _, _ in rates}, set(tokens))
        with UNIT_TABLE.open(encoding='utf-8') as stream:
            masters = {row['3HriTp6B']: row for row in map(json.loads, stream)}
        for token, unit, rate in rates:
            with self.subTest(unit=unit):
                master = masters[unit]
                self.assertEqual(master['2odVXyT8'], '1')
                role = master['27GkYdEu']
                values = [0] * len(tokens)
                if role == '9':
                    values[0] = int(master['N85uJT1d']) + bonus[int(master['9fW0TePj'])]
                else:
                    self.assertIn(role, ('12', '13'))
                    index = 8 if role == '13' else 2
                    values[index:index+6] = map(int, master['Y2X8d5R7'].split(','))
                    if role == '12':
                        values[1] = int(master['1Rf2VDoI'])
                self.assertEqual([(t, v) for t, v in zip(tokens, values) if v], [(token, int(rate))])

    def test_binary_manifest_keeps_existing_nodes_and_appends_isolated_provider(self):
        names = ['name', 'exported', 'process', 'authorities', 'http://schemas.android.com/apk/res/android',
                 'application', 'provider', 'queries', 'package', ':save_restart']
        data = bytearray()
        offsets = []
        for name in names:
            offsets.append(len(data))
            data.extend(struct.pack('<H', len(name)) + name.encode('utf-16-le') + bytes(2))
        data.extend(bytes(-len(data) % 4))
        start = 28 + len(names) * 4
        sections = struct.pack('<HH6I', 1, 28, start + len(data), len(names), 0, 0, start, 0)
        sections += struct.pack('<10I', *offsets) + data
        original = struct.pack('<HHI', 0x180, 8, 8)
        sections += original
        for tag in ('queries', 'application'):
            sections += struct.pack('<HH5I', 0x103, 16, 24, 0, 0xffffffff, 0xffffffff, names.index(tag))
        patched = editor_manifest(struct.pack('<HHI', 3, 8, 8 + len(sections)) + sections)
        self.assertEqual(len(patched), struct.unpack_from('<I', patched, 4)[0])
        count = struct.unpack_from('<I', patched, 16)[0]
        start = 8 + struct.unpack_from('<I', patched, 28)[0]
        def read_name(off):
            i = start + off
            size, = struct.unpack_from('<H', patched, i)
            return patched[i+2:i+2+2*size].decode('utf-16-le')
        actual = [read_name(off) for off in struct.unpack_from(f'<{count}I', patched, 36)]
        self.assertEqual(actual, names + [EDITOR_PACKAGE, PROVIDER, AUTHORITY])
        pos = 8 + struct.unpack_from('<I', patched, 12)[0]
        self.assertEqual(patched[pos:pos+8], original)
        nodes = []
        while pos < len(patched):
            chunk, _, length = struct.unpack_from('<HHI', patched, pos)
            self.assertGreaterEqual(length, 8)
            if chunk == 0x102:
                tag = actual[struct.unpack_from('<I', patched, pos+20)[0]]
                attrs = {}
                for ns, name, _, _, _, kind, value in struct.iter_unpack('<IIIHBBI', patched[pos+36:pos+length]):
                    self.assertEqual(ns, 4)
                    attrs[actual[name]] = actual[value] if kind == 3 else bool(value)
                nodes.append((tag, attrs))
            pos += length
        self.assertEqual(nodes, [('package', {'name': EDITOR_PACKAGE}),
                                 ('provider', {'name': PROVIDER, 'exported': True,
                                               'process': ':save_restart', 'authorities': AUTHORITY})])
        with self.assertRaisesRegex(ValueError, 'preexisting'):
            editor_manifest(patched)

    def test_incompatible_bases_rejected(self):
        for data in (b'', b'not an android manifest', bytes(64)):
            with self.assertRaises(ValueError):
                editor_manifest(data)

    def test_unreviewed_limits_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'test.zip'
            with ZipFile(path, 'w') as z:
                z.writestr('catalog.tsv', '21\t302000100\tname\ttext\t9999999\t\tbody\ticon\n')
                z.writestr('levels.tsv', '')
            with self.assertRaisesRegex(ValueError, 'reviewed'):
                editor_tables(path)

    @unittest.skipUnless(JAR.is_file() and CATALOG.is_file() and (CHECK / 'material-changes.json').is_file(),
                         'Run the sibling save editor tests/roundtrip.py and set ANDROID_JSON_JAR')
    def test_editor_game_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            for name, data in editor_tables(CATALOG).items():
                (home / Path(name).name).write_bytes(data)
            with ZipFile(CHECK / 'ExviusDemo.zip') as archive:
                (home / 'input.json').write_bytes(archive.read('campaign.json'))
            with ZipFile(CHECK / 'Edited.zip') as archive:
                expected = json.loads(archive.read('campaign.json'))
            (home / 'changes.json').write_bytes((CHECK / 'changes.json').read_bytes())
            (home / 'material-changes.json').write_bytes((CHECK / 'material-changes.json').read_bytes())
            with ZipFile(CHECK / 'PointBanks.zip') as archive:
                (home / 'populated.json').write_bytes(archive.read('campaign.json'))
            subprocess.run(['javac', '--release', '8', '-encoding', 'UTF-8', '-cp', str(JAR), '-d', tmp,
                            str(LOCAL / 'EditorCampaign.java'), str(LOCAL / 'EditorStore.java'),
                            str(HERE / 'tests/EditorStoreTest.java')], check=True)
            subprocess.run(['java', '-ea', '-cp', tmp + os.pathsep + str(JAR),
                            'com.exvius.local.EditorStoreTest', tmp], check=True)
            projection = json.loads((home / 'projection.json').read_bytes())
            self.assertEqual(set(projection), {'currencies', 'inventory', 'identity', 'rank', 'roster', 'common_points'})
            self.assertEqual(projection['common_points'], {})
            self.assertEqual(set(projection['currencies']), {'lapis_free', 'lapis_paid', 'gil'})
            self.assertNotIn('nv_ex_level', projection['roster'][0])
            self.assertEqual(json.loads((home / 'output.json').read_bytes()), expected)
            original = json.loads((home / 'input.json').read_bytes())
            material = json.loads((home / 'material-result.json').read_bytes())
            with ZipFile(CHECK / 'Materials.zip') as archive:
                self.assertEqual(material, json.loads(archive.read('campaign.json')))
            with ZipFile(CHECK / 'Zeroed.zip') as archive:
                self.assertEqual(json.loads((home / 'zeroed.json').read_bytes()), json.loads(archive.read('campaign.json')))
            bank = material.pop('exvius_unit_points')['banks']['0']
            self.assertEqual(len(bank), 14)
            self.assertEqual(json.loads((home / 'material-preview.json').read_bytes())['common_points'], bank)
            self.assertEqual(original, material, 'Material-only edits must preserve every other field')


if __name__ == '__main__':
    unittest.main()
