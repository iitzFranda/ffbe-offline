import hashlib
from io import BytesIO
import json
from pathlib import Path
import struct
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import zlib

from keystone import KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN, Ks
from verify_zh_cn_resources import check_battle, check_frames, check_text

from build_zh_cn_preview import (GAME_SCENE_GET_TEXT, GAME_SPRITE_FROM_FRAME, MAX_UI_FRAMES,
                                 FOOTER_FRAMES, complete_footer,
                                 SHARED_TELLERS, pack_story_data, read_scene_rows,
                                 RELEASE_CERT_SHA256, TEXT_MANAGER_GET_TEXT,
                                 SHOP_TEXT_RANGES, shop_layout, official_layout, encode_catalog,
                                 UNIT_TEXT_RANGES, UNIT_TEXT_TARGETS, ZH_CN_VERSION_CODE, ZH_CN_VERSION_NAME, assemble,
                                 assemble_block, check_release_signer, pack_sort_sprites, read_catalog, standalone_identity,
                                 ui_call_sites)


class SeparateInstallTests(unittest.TestCase):
    def test_reviewed_cpk_texture_branch_accepts_plain_paths_only(self):
        from build_zh_cn_preview import read_assembly
        src = read_assembly(Path(__file__).with_name("zh_cn_sort_sprites_arm64.s"))
        code = src.split("vortex_cpk_read:", 1)[1].split("shop_banner_read:", 1)[0]
        constants = src[src.index("vortex_spd_prefix:"):]
        origin = 0x04420000
        assembler = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
        blob = assemble_block(assembler, code + "\nreturn_sort_frame:\nret\nread_ui_tile_catalog:\nret\n" +
                              constants, origin)
        self.assertEqual(blob[:4], assemble(assembler, "bl #0x01ef2154", origin))
        self.assertIn(b"spd_\x00event_\x00global_spd_\x00", blob)
        for size in (4, 6, 11):
            self.assertIn(assemble(assembler, f"mov w2, #{size}", origin), blob)
        for cmd, count in (("bl #0x01384260", 1), ("bl #0x01367210", 3)):
            self.assertEqual(sum(blob[i:i+4] == assemble(assembler, cmd, origin+i)
                                 for i in range(0, len(blob), 4)), count)

    def test_battle_edits_affect_only_display_parameters(self):
        def table(zh='', flag='1', english='3,"Mary","Stay!",4|100|1&5,"Guard!",1,2,-7#4,0'):
            col = english + ('~ZH_CN~' + zh if zh else '')
            return json.dumps(dict(P_COMMAND_PARAM_LOCAL=col + '^' + col, P_SKIP_FLG=flag,
                                   P_COMMAND='1:4:31', P_BATTLE_SCRIPT_INFO='1')).encode()
        ok = '3,"玛莉","留下来！",4|100|1&5,"防守！",1,2,-7#4,0'
        self.assertEqual(check_battle(table(), table(ok)), 1)
        for invalid in (table(ok, flag='0'), table(ok, english='changed'), table(ok.replace('100', '150')),
                        table(ok.replace('3,', '5,')), table(ok.replace(',4|', ',9|')),
                        table(ok.replace('-7#4', '-6#4')), table(ok.replace('防守！', '防守！#撤退！')),
                        table(ok.replace('留下来！', '走|开'))):
            with self.assertRaises(ValueError):
                check_battle(table(), invalid)

    def test_elle_repair_never_relabels_other_soldiers_or_changes_timing(self):
        source = '10^<name=300001>Hello<wait=60>there!<keywait>^^^^^^^'
        corrected = '<name_npc=100002600>你好<wait=60>啊！<keywait>'
        key = hashlib.sha256(source.encode('utf8')).hexdigest()[:16]
        with tempfile.TemporaryDirectory() as tmp, patch('build_zh_cn_preview.ELLE_REPLIES', {key}):
            path = Path(tmp) / 'scene-rows.json'
            path.write_text(json.dumps({source: corrected}), encoding='utf8')
            self.assertEqual(read_scene_rows(path), {source: corrected})
            for row, text in ((source.replace('10^', '12^'), corrected),
                              (source, corrected.replace('2600', '2700')),
                              (source, corrected.replace('wait=60', 'wait=20'))):
                path.write_text(json.dumps({row: text}), encoding='utf8')
                with self.assertRaisesRegex(ValueError, 'markers'):
                    read_scene_rows(path)

    def test_malformed_pause_only_permits_exact_reviewed_replacement(self):
        source = '10^<name=1>Hello<wait-30>there!<keywait>^^^^^^^'
        fixed = '<name=1>你<br>好！<wait=30><keywait>'
        key = hashlib.sha256(source.encode('utf8')).hexdigest()[:16]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'scene-rows.json'
            path.write_text(json.dumps({source: fixed}), encoding='utf8')
            with self.assertRaisesRegex(ValueError, 'markers'):
                read_scene_rows(path)
            with patch.dict('build_zh_cn_preview.SCENE_PAUSE_TYPOS', {key: ('<wait-30>', '<wait=30>')}):
                self.assertEqual(read_scene_rows(path), {source: fixed})
                for original, text in ((source.replace('10^', '11^'), fixed), (source, fixed.replace('30', '40')),
                                       (source, fixed.replace('<wait=30>', '')), (source, fixed + '<wait=1>'),
                                       (source, fixed.replace('<keywait>', '<page>'))):
                    path.write_text(json.dumps({original: text}), encoding='utf8')
                    with self.assertRaisesRegex(ValueError, 'markers'):
                        read_scene_rows(path)

    def test_scene_key_includes_source_and_every_locale(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'scene-rows.json'
            first = '300001^Hello^你好^^^^^^'
            second = '300001^Hello^您好^^^^^^'
            third = '210002^<name=100001><br>Wait!^<name=100001><br>等一下！^^^^^^'
            pairs = {first: '你好', second: '您好', third: '<name=100001><br>等等！'}
            path.write_text(json.dumps(pairs), encoding='utf8')
            self.assertEqual(read_scene_rows(path), pairs)
            self.assertFalse(read_scene_rows(None))
            paths = [path]
            index, content = encode_catalog(pairs)
            blob = index + content
            self.assertEqual(check_text(blob, paths, {})[0], 3)
            for source in pairs:
                self.assertIn(source.encode('utf8'), content)
            for invalid in ({'MST_NAME_1': '错误'}, {first: ''}, {first: '甲^乙'},
                            {third: '<name=100000><br>等等！'}, {third: '等等！'},
                            {second: '错\x00误'}, {first: '字' * 3000}):
                path.write_text(json.dumps(invalid), encoding='utf8')
                with self.assertRaises(ValueError):
                    read_scene_rows(path)
            path.write_text('{"a": "甲", "a": "乙"}', encoding='utf8')
            with self.assertRaisesRegex(ValueError, 'Duplicate'):
                read_scene_rows(path)

    def test_only_the_reviewed_shared_tellers_enter_r54(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = b'0' * 1912004

            def package(paths, revision):
                bundle = root / 'scenes.tar'
                with tarfile.open(bundle, 'w') as out:
                    for name in paths:
                        entry = tarfile.TarInfo(name)
                        entry.size = len(data)
                        out.addfile(entry, BytesIO(data))
                return pack_story_data(bundle, root, revision=revision)

            with self.assertRaisesRegex(ValueError, 'common speaker'):
                package([SHARED_TELLERS], 54)
            with patch('build_zh_cn_preview.SHARED_TELLERS_SHA256', hashlib.sha256(data).hexdigest()):
                for revision in (39, 50, 55):
                    with self.assertRaisesRegex(ValueError, 'Unexpected story'):
                        package([SHARED_TELLERS], revision)
                for paths in ([SHARED_TELLERS.replace('Ver94', 'Ver95')],
                              [SHARED_TELLERS, SHARED_TELLERS],
                              [SHARED_TELLERS.replace('/common/', '/common/../')]):
                    with self.assertRaisesRegex(ValueError, 'Unexpected story'):
                        package(paths, 54)
                path, metadata = package([SHARED_TELLERS], 54)
                self.assertIn('revision=54', metadata)
                self.assertIn('unpackedSize=1912004', metadata)
                with zipfile.ZipFile(path) as archive:
                    self.assertEqual(archive.read('native/' + SHARED_TELLERS), data)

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


class OfficialDisplayTests(unittest.TestCase):
    def test_common_labels_have_an_exclusive_range_before_all_other_data(self):
        keys = {"MST_UNIT_NAME_8": "兵员", "STEP 1 / 4": "第一阶", "Z_TEXT": "末尾", "A_TEXT": "开始"}
        index, records = encode_catalog(keys, {"Z_TEXT", "A_TEXT"})
        self.assertEqual(struct.unpack_from("<II", index), (4, 0))
        names, hashes = {}, []
        for hashed, offset, ordinal in struct.iter_unpack("<QII", index[8:]):
            n, size = struct.unpack_from("<HH", records, offset)
            name = records[offset+4:offset+4+n].decode()
            names[ordinal] = name
            hashes.append(hashed)
            self.assertEqual(records[offset+4+n:offset+4+n+size].decode(), keys[name])
        self.assertEqual({names[0], names[1]}, {"A_TEXT", "Z_TEXT"})
        self.assertEqual(hashes, sorted(hashes))
        with self.assertRaisesRegex(ValueError, "Missing shared"):
            encode_catalog(keys, {"NO_SUCH_KEY"})

    def test_compressed_lookup_offsets_order_and_both_locales_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "ui.zip"
            names = ["sort_z.png", "sort_a.png", "sort_99.png"]
            rgba = {}
            with zipfile.ZipFile(file, "w") as z:
                z.writestr("frames.json", json.dumps({n: {"rect": [1, 2, 9, 7], "atlas": [20, 24]}
                                                     for n in names}))
                for idx, name in enumerate(names):
                    for lang, color in (("en", 4), ("cn", 43)):
                        rgba[lang, name] = bytes((idx, color, color+idx, 255)) * 63
                        z.writestr(f"{lang}/{name}.rgba", rgba[lang, name])
            binary = pack_sort_sprites(file, compressed=True)
            with zipfile.ZipFile(file) as archive:
                self.assertEqual(check_frames(b"header" + binary, 6, archive), 3)
                with self.assertRaisesRegex(ValueError, "following"):
                    check_frames(binary + b"!", 0, archive)
                with self.assertRaisesRegex(ValueError, "pixel length"):
                    check_frames(binary[:-1], 0, archive)
            self.assertEqual(struct.unpack_from("<II", binary), (len(names), 1))
            for idx, expected in enumerate(sorted(names)):
                row = struct.unpack_from("<4f2H5IQ", binary, 8 + 48*idx)
                self.assertEqual(row[:6], (1, 2, 9, 7, 20, 24))
                self.assertEqual(binary[row[6]:].split(b"\0", 1)[0].decode(), expected)
                self.assertEqual(row[9:], (0, 0, 0))
                for lang, offset in zip(("en", "cn"), row[7:9]):
                    stored, length = struct.unpack_from("<II", binary, offset)
                    self.assertEqual(length, 252)
                    self.assertEqual(zlib.decompress(binary[offset+8:offset+8+stored]), rgba[lang, expected])
            for constant in ("MAX_UI_TILE_BYTES", "MAX_INFLATED_UI_BYTES", "MAX_UI_SPRITE_BYTES"):
                with patch("build_zh_cn_preview." + constant, 100):
                    with self.assertRaisesRegex(ValueError, "size limit"):
                        pack_sort_sprites(file, compressed=True)

    def test_installed_catalog_verifier_rejects_wrong_shared_key_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'text.json'
            full = {'A': '兵员', 'B': '道具', 'C': '任务'}
            shared = {'C': full['C']}
            path.write_text(json.dumps(full), encoding='utf8')
            index, rows = encode_catalog(full, shared)
            payload = b'header' + index + rows
            self.assertEqual(check_text(payload, [path], shared), (3, (len(payload)+7) & ~7))
            with self.assertRaisesRegex(ValueError, 'directory or payload'):
                check_text(payload, [path], {'A': full['A']})
            with self.assertRaisesRegex(ValueError, 'Conflicting translations'):
                check_text(payload, [path], {'C': '不同的任务'})

    def test_approved_official_frame_cannot_be_moved_or_resized(self):
        frame = {"confirm.png": {"atlas": [120, 80], "rect": [8, 10, 100, 40], "scope": "official"}}
        self.assertEqual(official_layout({"other.png": {}}), {})
        digest = hashlib.sha256(json.dumps(frame, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        with patch("build_zh_cn_preview.OFFICIAL_LAYOUT_SHA256", digest):
            self.assertEqual(official_layout(frame), frame)
            frame["confirm.png"]["rect"][2] -= 1
            with self.assertRaisesRegex(ValueError, "official UI layout"):
                official_layout(frame)

    def test_footer_replaces_captions_only_with_all_states_available(self):
        self.assertFalse(complete_footer(None))
        self.assertEqual(len(FOOTER_FRAMES), 12)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "captions.zip"
            for keys, want in [(FOOTER_FRAMES, True), (FOOTER_FRAMES - {"footer_btn_gacha_on.png"}, False)]:
                meta = {k: {"scope": "official"} for k in keys}
                encoded = json.dumps(meta, sort_keys=True, separators=(',', ':')).encode()
                with zipfile.ZipFile(path, "w") as z:
                    z.writestr("frames.json", encoded)
                with patch("build_zh_cn_preview.OFFICIAL_LAYOUT_SHA256", hashlib.sha256(encoded).hexdigest()):
                    self.assertEqual(complete_footer(path), want)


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

    def test_title_menu_keeps_english_objects_and_adds_chinese_labels(self):
        source = Path(__file__).with_name('zh_cn_options_arm64.s').read_text(encoding='utf-8')
        _, marker, tail = source.partition('title_localize_label:')
        self.assertTrue(marker)
        routine, data_marker, _ = tail.partition('\noptions_caption_font:')
        self.assertTrue(data_marker)
        _, strings_marker, string_data = source.partition('\n.balign 8\ntitle_zh_manage_saves:')
        self.assertTrue(strings_marker)

        assembler = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
        origin = 0x04419800
        snippet = 'title_localize_label:' + routine + '\n.balign 8\ntitle_zh_manage_saves:' + string_data
        blob = assemble_block(assembler, snippet, origin)

        # Verify the four 24-byte libc++ short std::string payloads at the aligned tail.
        expected = (
            ('title_zh_manage_saves', '管理存档'),
            ('title_zh_bug_report', '问题反馈'),
            ('title_zh_new_game', '新游戏'),
            ('title_zh_continue', '继续'),
        )
        strings_start = len(blob) - 24 * len(expected)
        self.assertEqual((origin + strings_start) % 8, 0)
        for index, (label, text) in enumerate(expected):
            self.assertIn(label + ':', snippet)
            encoded = text.encode('utf-8')
            self.assertLessEqual(len(encoded), 22)
            slot = blob[strings_start + 24 * index:strings_start + 24 * (index + 1)]
            self.assertEqual(slot[0], len(encoded) * 2)
            self.assertEqual(slot[1:1 + len(encoded)], encoded)
            self.assertEqual(slot[1 + len(encoded):], bytes(23 - len(encoded)))

        # Verify language gating, English object checks, and return branches to 0x4228ec0.
        self.assertIn('cmp w9, #2', routine)
        for offset in ('#0x630', '#0x648', '#0x660', '#0x678'):
            self.assertIn(offset, routine)
        tail_branches = [
            pos for pos in range(0, strings_start, 4)
            if blob[pos:pos + 4] == assemble(assembler, 'b #0x4228ec0', origin + pos)
        ]
        self.assertEqual(len(tail_branches), 5)

        builder = Path(__file__).with_name('build_zh_cn_preview.py').read_text(encoding='utf-8')
        self.assertIn("entry_labels += ('title_localize_label',)", builder)
        self.assertIn('0x04229224, 0x04229244, 0x04229284, 0x042292a4', builder)


if __name__ == '__main__':
    unittest.main()
