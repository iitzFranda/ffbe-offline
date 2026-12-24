import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from keystone import KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN, Ks

from build_zh_cn_preview import (GAME_SCENE_GET_TEXT, GAME_SPRITE_FROM_FRAME, MAX_UI_FRAMES,
                                 RELEASE_CERT_SHA256, TEXT_MANAGER_GET_TEXT,
                                 SHOP_TEXT_RANGES, shop_layout,
                                 UNIT_TEXT_RANGES, UNIT_TEXT_TARGETS, ZH_CN_VERSION_CODE, ZH_CN_VERSION_NAME, assemble,
                                 assemble_block, check_release_signer, pack_sort_sprites, read_catalog, standalone_identity,
                                 ui_call_sites)


class SeparateInstallTests(unittest.TestCase):
    def test_master_template_keys_and_unsigned_lengths(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'master.json'

            def read(key, text, master=True):
                path.write_text(json.dumps({key: text}), encoding='utf-8')
                return read_catalog(path, 8192, master=master)

            composite = 'MST_DESCRIPTION_FORMAT_1,13,69,22'
            self.assertEqual(read(composite, '甲' * 21845)[composite], '甲' * 21845)
            self.assertEqual(read('FIELD_EFFECT_EXPLAIN_LONG_12', '火'), {'FIELD_EFFECT_EXPLAIN_LONG_12': '火'})
            for key in ('FIELD_UNRELATED_12', 'UI_NAME', 'MST_NAME_1,2', 'MST_DESCRIPTION_FORMAT_1,',
                        'MST_DESCRIPTION_FORMAT_1,1,other', 'MST_DESCRIPTION_FORMAT_1,1' + ',2' * 50):
                with self.assertRaises(ValueError):
                    read(key, '火')
            with self.assertRaises(ValueError):
                read(composite, '火', master=False)
            with self.assertRaises(ValueError):
                read(composite, '甲' * 21846)
            with self.assertRaises(ValueError):
                read('MST_UNIT_NAME_1', '甲' * 2731)

    def test_package_authorities_and_launcher_are_isolated(self):
        package = 'com.exvius.offline.test'
        fields = [package + suffix for suffix in ('', '.androidx-startup', '.fileprovider',
                                                   '.save_restart', '.localgame')]
        fields.extend(['Exvius', 'Exvius Offline', 'Unrelated', 'offline.2.11'])
        manifest = ('\0'.join(fields) + '\0').encode('utf-16le')
        changed = standalone_identity('AndroidManifest.xml', manifest)
        self.assertEqual(len(changed), len(manifest))
        result = changed.decode('utf-16le').split('\0')
        self.assertEqual(result[:5], [name.replace('.test', '.zhcn') for name in fields[:5]])
        self.assertIn('简中测试版', result[6])
        self.assertEqual(result[7], 'Unrelated')
        self.assertEqual(result[8], 'offline.2.11')
        flag = bytes.fromhex('05000000 ffffffff 08000012 ffffffff')
        version = bytes.fromhex('80000000 16000000 ffffffff 08000010 b9230000')
        source = manifest + version + flag
        release = standalone_identity('AndroidManifest.xml', source, release=True)
        self.assertEqual(len(release), len(source))
        self.assertGreater(ZH_CN_VERSION_CODE, 9145)
        self.assertIn(version[:-4] + struct.pack('<I', ZH_CN_VERSION_CODE), release)
        self.assertNotIn(version, release)
        self.assertEqual(standalone_identity('AndroidManifest.xml', source)[len(manifest):], version + flag)
        self.assertTrue(release.endswith(flag[:-4] + bytes(4)))
        fields = release[:len(manifest)].decode('utf-16le').split('\0')
        self.assertIn('简中离线版', fields[6])
        self.assertEqual(fields[8], ZH_CN_VERSION_NAME)
        for extra in (b'', flag * 2):
            with self.assertRaisesRegex(ValueError, 'debuggable'):
                standalone_identity('AndroidManifest.xml', manifest + version + extra, release=True)
        for bad in (b'', version * 2, version[:-4] + struct.pack('<I', 9146)):
            with self.assertRaisesRegex(ValueError, 'versionCode'):
                standalone_identity('AndroidManifest.xml', manifest + bad + flag, release=True)
        with self.assertRaisesRegex(ValueError, 'offline.2.11'):
            standalone_identity('AndroidManifest.xml', source.replace('offline.2.11'.encode('utf-16le'),
                                                                     'offline.2.12'.encode('utf-16le')), release=True)
        table = (package + '\0').encode('utf-16le')
        self.assertEqual(standalone_identity('resources.arsc', table),
                         'com.exvius.offline.zhcn\0'.encode('utf-16le'))
        self.assertEqual(standalone_identity('classes.dex', manifest), manifest)

    def test_release_requires_one_expected_signer(self):
        expected = f'Signer #1 certificate SHA-256 digest: {RELEASE_CERT_SHA256}\n'
        check_release_signer(expected)
        for report in ('', expected.replace(RELEASE_CERT_SHA256, '0' * 64),
                       expected + expected.replace('#1', '#2')):
            with self.assertRaises(ValueError):
                check_release_signer(report)

    def test_unrecognized_manifest_is_not_rewritten(self):
        with self.assertRaises(ValueError):
            standalone_identity('AndroidManifest.xml', b'other')


class UnitFrameTests(unittest.TestCase):
    def pack(self, key, width, height):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "unit.zip"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("frames.json", json.dumps({key: {"rect": [0, 0, width, height],
                                                           "atlas": [2048, 2048]}}))
                for language, rgba in (("en", b"\x01"), ("cn", b"\x02")):
                    z.writestr(f"{language}/{key}.rgba", rgba * (width * height * 4))
            return pack_sort_sprites(path)

    def test_equipment_and_skill_frames_keep_both_languages(self):
        for key, width, height in (("search_bar.png", 640, 28), ("unit_leaderskillbg.png", 640, 92),
                                   ("minibutton_label_party_batchselection.png", 128, 24),
                                   ("unit_status_label_physics_avoid.png", 92, 20)):
            n = width * height * 4
            self.assertTrue(self.pack(key, width, height).endswith(b"\x01" * n + b"\x02" * n))

    def test_unreviewed_and_resized_large_frames_are_rejected(self):
        for key in ("unit_leaderskillbg.png", "search_bar.png", "unit_label_new.png",
                    "commonR_btnDiamondM_other-off.png", "unit_magic_lv.png",
                    "unit_raritystar_nvplus2.png", "tuto35000_12.png"):
            with self.assertRaises(ValueError):
                self.pack(key, 32, 32)

    def test_both_preview_buttons_and_pressed_states_have_distinct_sizes(self):
        for key, width, height in (("commonR_btnDiamondM_maxStatus-off.png", 112, 112),
                                   ("gacha_btn_raritymax_info_normal.png", 72, 78),
                                   ("gacha_btn_raritymax_info_on.png", 72, 78),
                                   ("gacha_btn_bs_normal.png", 84, 78),
                                   ("gacha_btn_bs_on.png", 84, 78),
                                   ("unit_bs_button1.png", 112, 88), ("unit_bs_button2.png", 112, 88)):
            self.assertEqual(self.pack(key, width, height)[:4], (1).to_bytes(4, "little"))
            with self.assertRaises(ValueError):
                self.pack(key, width - 1, height)

    def test_expanded_catalog_keeps_count_and_payload_limits(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "catalog.zip"
            frames = {f"sort_test_{i}.png": {"rect": [0, 0, 1, 1], "atlas": [1, 1]}
                      for i in range(1026)}
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("frames.json", json.dumps(frames))
                for name in frames:
                    for locale in ("en", "cn"):
                        z.writestr(f"{locale}/{name}.rgba", bytes(4))
            self.assertEqual(int.from_bytes(pack_sort_sprites(path)[:4], "little"), 1026)
            with patch("build_zh_cn_preview.MAX_UI_SPRITE_BYTES", 1026 * 48 + 10):
                with self.assertRaisesRegex(ValueError, "size limit"):
                    pack_sort_sprites(path)
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("frames.json", json.dumps(dict.fromkeys(range(MAX_UI_FRAMES + 1))))
            with self.assertRaisesRegex(ValueError, "UI frames"):
                pack_sort_sprites(path)


class ShopDisplayTests(unittest.TestCase):
    def test_extra_caption_keys_are_explicit_and_do_not_expand_the_master_key_syntax(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "catalog.json"
            for key in ("STEP 1 / 7", "10+1 summons", "1 summon", "Season: ",
                        "Spend 10,000,000 Gil to restore this shop's limited stock?"):
                path.write_text(json.dumps({key: "测试"}), encoding="utf8")
                self.assertEqual(read_catalog(path), {key: "测试"})
                with self.assertRaises(ValueError):
                    read_catalog(path, master=True)
            for key in ("STEP 1 / 70/2", "foo/bar", "10+1 summons!", "MST_SHOP_NAME_2/3"):
                path.write_text(json.dumps({key: "测试"}), encoding="utf8")
                with self.assertRaises(ValueError):
                    read_catalog(path)

    def test_shop_scope_does_not_authorize_extra_frames_or_moved_pixel_bands(self):
        self.assertEqual(shop_layout({"ordinary.png": {"atlas": [24, 24]}}), {})
        fake = {"fake.png": {"scope": "shop", "atlas": [18, 9], "rect": [0, 0, 12, 6]}}
        with self.assertRaisesRegex(ValueError, "shop UI layout"):
            shop_layout(fake)
        digest = hashlib.sha256(json.dumps(fake, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        with patch('build_zh_cn_preview.SHOP_LAYOUT_SHA256', digest):
            self.assertEqual(shop_layout(fake), fake)
            fake["fake.png"]["rect"][1] = 1
            with self.assertRaisesRegex(ValueError, "shop UI layout"):
                shop_layout(fake)

    def test_shop_getters_only_redirect_text_and_preserve_non_text_calls(self):
        assembler = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
        self.assertTrue(all(left[1] <= right[0] for left, right in zip(SHOP_TEXT_RANGES, SHOP_TEXT_RANGES[1:])))
        for start, end in SHOP_TEXT_RANGES:
            self.assertTrue(start % 4 == end % 4 == 0 and end > start)
            targets = (TEXT_MANAGER_GET_TEXT, 0x01345ae0, GAME_SCENE_GET_TEXT, GAME_SPRITE_FROM_FRAME)
            code = b''.join(assemble(assembler, f'bl #{target:#x}', start + i * 4)
                            for i, target in enumerate(targets))
            sites = list(ui_call_sites(code, [(0, start, len(code))], [(start, start + len(code))], UNIT_TEXT_TARGETS))
            self.assertEqual(sites, [(start, 0, 'options_text_manager'), (start + 8, 8, 'options_get_text')])


class AssemblyTests(unittest.TestCase):
    def test_extended_unit_scenes_redirect_only_direct_text_calls(self):
        assembler = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
        start, end = UNIT_TEXT_RANGES[0]
        self.assertTrue(all(begin < stop and begin % 4 == stop % 4 == 0
                            for begin, stop in UNIT_TEXT_RANGES))
        self.assertTrue(all(left[1] <= right[0] for left, right in zip(UNIT_TEXT_RANGES, UNIT_TEXT_RANGES[1:])))
        targets = [GAME_SCENE_GET_TEXT, GAME_SPRITE_FROM_FRAME, TEXT_MANAGER_GET_TEXT, 0x013621c0]
        code = b''.join(assemble(assembler, f'bl #{address:#x}', start + i * 4)
                        for i, address in enumerate(targets))
        sites = list(ui_call_sites(code, [(0, start, len(code))], [(start, start + len(code))], UNIT_TEXT_TARGETS))
        self.assertEqual(sites, [(start, 0, 'options_get_text'), (start + 8, 8, 'options_text_manager')])

    def test_external_addresses_after_inline_data(self):
        assembler = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
        origin = 0x04355FF0
        call = 'bl #0x0137e210'
        page = 'adrp x9, #0x039b4000'
        source = f'b code\n.asciz "abcd"\n.balign 4\ncode:\n{call}\n{page}'

        code = assemble_block(assembler, source, origin)

        self.assertEqual(code[:4], assemble(assembler, f'b #{origin + 12:#x}', origin))
        self.assertEqual(code[4:9], b'abcd\0')
        self.assertEqual(code[12:16], assemble(assembler, call, origin + 12))
        self.assertEqual(code[16:20], assemble(assembler, page, origin + 16))


if __name__ == '__main__':
    unittest.main()
