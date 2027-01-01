"""Checks for the display paths used by the offline title and slot selector."""
from __future__ import annotations

import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from keystone import Ks, KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN

from build_zh_cn_preview import assemble, assemble_block, byte_directive
from offline_captions import DRAW_LABELS, REPORT_LABELS, SAVE_LABELS, bind_labels, localize_literals, render_label_code


HERE = Path(__file__).resolve().parent
SDK = Path(os.getenv('ANDROID_HOME') or os.getenv('ANDROID_SDK_ROOT') or '.')
PLATFORM = SDK / 'platforms/android-33/android.jar'
JSON_JAR = Path(os.getenv('ANDROID_JSON_JAR', HERE.parents[2] / 'ffbe-save-editor/build/release-010/android-json.jar'))


class ProfileCaptionTests(unittest.TestCase):
    @unittest.skipUnless(PLATFORM.is_file() and JSON_JAR.is_file(), 'Requires android-33 and ANDROID_JSON_JAR')
    def test_localize_only_a_placeholder(self):
        source = HERE.parent / 'memorial/android/src/main/java'
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(['javac', '--release', '8', '-encoding', 'UTF-8', '-cp', str(PLATFORM),
                            '-sourcepath', str(source), '-d', tmp, str(source / 'com/exvius/local/SaveSlots.java'),
                            str(HERE / 'tests/SlotLabelTest.java')], check=True)
            cp = os.pathsep.join([tmp, str(JSON_JAR), str(PLATFORM)])
            subprocess.run(['java', '-ea', '-cp', cp, 'com.exvius.local.SlotLabelTest'], check=True)


def word(code, offset):
    return struct.unpack_from("<I", code, offset)[0]


class DisplaySites(unittest.TestCase):
    def setUp(self):
        self.assembler = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)

    def op(self, instruction, address):
        return assemble(self.assembler, instruction, address)

    def test_title_and_slot_literals_select_one_pointer_without_touching_flags(self):
        start = 0x441c000
        blob = assemble_block(self.assembler, render_label_code(byte_directive), start)
        cursor = 0
        for address, reg, literal, english, text in DRAW_LABELS:
            with self.subTest(label=english):
                pc = start + cursor
                # Only use the destination register, with no linking call and
                # no flag-changing SUBS. Working... is immediately followed by CSEL.
                instructions = [
                    f"adrp x{reg}, #0x3977000", f"ldr x{reg}, [x{reg}, #0xb70]",
                    f"cbz x{reg}, #{pc+32:#x}", f"ldr w{reg}, [x{reg}, #0x160]",
                    f"sub w{reg}, w{reg}, #2", f"cbnz w{reg}, #{pc+32:#x}",
                ]
                for i, op in enumerate(instructions):
                    at = cursor + i*4
                    self.assertEqual(blob[at:at+4], self.op(op, start+at))
                adr = word(blob, cursor+24)
                self.assertEqual(adr & 0x9f00001f, 0x10000000 | reg)
                displacement = (((adr >> 5) & 0x7ffff) << 2) | ((adr >> 29) & 3)
                self.assertEqual(displacement, 20)
                for delta in (28, 40):
                    self.assertEqual(blob[cursor+delta:cursor+delta+4],
                                     self.op(f"b #{address+4:#x}", pc+delta))
                self.assertEqual(blob[cursor+32:cursor+40],
                                 self.op(f"adrp x{reg}, #{literal & ~4095:#x}", pc+32) +
                                 self.op(f"add x{reg}, x{reg}, #{literal & 4095:#x}", pc+36))
                data = text.encode("utf8") + bytes(1)
                self.assertEqual(blob[cursor+44:cursor+44+len(data)], data)
                cursor = (cursor+44+len(data)+3) & ~3
        self.assertEqual(cursor, len(blob))

    def test_draw_sites_reject_drift_and_preserve_the_english_data(self):
        base = min(row[0] for row in DRAW_LABELS) - 16
        data = bytearray(max(row[2] for row in DRAW_LABELS) + 512 - base)
        entries = {}
        for i, (address, reg, literal, original, _) in enumerate(DRAW_LABELS):
            entries[f"draw_label_{address:x}"] = 0x441c000 + 4*i
            pos = address-base
            data[pos-4:pos] = self.op(f"adrp x{reg}, #{literal & ~4095:#x}", address-4)
            data[pos:pos+4] = self.op(f"add x{reg}, x{reg}, #{literal & 4095:#x}", address)
            data[literal-base:literal-base+len(original)] = original.encode("ascii")
        result = data.copy()
        bind_labels(data, result, entries, lambda va, size: va-base, self.op)
        for address, _, _, _, _ in DRAW_LABELS:
            pos = address-base
            self.assertEqual(result[pos:pos+4], self.op(f"b #{entries[f'draw_label_{address:x}']:#x}", address))
            result[pos:pos+4] = data[pos:pos+4]
        self.assertEqual(result, data)
        for pos in (DRAW_LABELS[0][0]-base, DRAW_LABELS[1][2]-base):
            mismatch = data.copy()
            mismatch[pos] ^= 1
            with self.assertRaises(ValueError):
                bind_labels(mismatch, result, entries, lambda va, size: va-base, self.op)


class DialogTests(unittest.TestCase):
    def test_methods_are_scoped_and_english_alternatives_preserved(self):
        untouched = '.method static filename()V\n    const-string v4, "New save"\n.end method\n'
        opening = '.method private static choices(I)V\n    const-string v4, "New save"\n.end method\n'
        labels = {"choices": {"New save": "新建存档"}}
        patched = localize_literals(untouched + opening, labels)
        self.assertTrue(patched.startswith(untouched))
        self.assertEqual(patched.count("simplifiedChineseUi()Z"), 1)
        self.assertIn('move-result v4\n    if-eqz v4, :ffbe_zh_caption_1_en', patched)
        self.assertIn('const-string v4, "新建存档"', patched)
        self.assertIn(':ffbe_zh_caption_1_en\n    const-string v4, "New save"', patched)
        with self.assertRaisesRegex(ValueError, "missing"):
            localize_literals(untouched, labels)
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            localize_literals(opening + opening, labels)

    def test_player_names_and_actions_are_not_translated(self):
        self.assertEqual(SAVE_LABELS["publish"]["Exported to Download/Exvius Saves/"],
                         "已导出至 Download/Exvius Saves/")
        blocks = SAVE_LABELS["perform"]
        before, after = "Rain-1 ABC", "Ｔｅｓｔ 2"
        line = blocks["Replace "] + before + blocks[" with "] + after + blocks["? A recovery copy will be kept."]
        self.assertEqual(line, "替换存档「Rain-1 ABC」为「Ｔｅｓｔ 2」？将保留一份可用于恢复的备份。")
        actions = {"new", "save", "export", "rename", "import", "delete", "cancel", "open"}
        self.assertTrue(all(actions.isdisjoint(labels) for labels in SAVE_LABELS.values()))

    def test_report_discloses_data_and_does_not_edit_mail_content(self):
        notice, = [v for k, v in REPORT_LABELS["showStyledBugReportDialog"].items()
                   if k.startswith("Reports include")]
        for term in ("问题描述", "日志", "设备信息", "存档", "邮件应用"):
            self.assertIn(term, notice)
        self.assertEqual(set(REPORT_LABELS["email"]), {"Choose email app", "Cancel"})


if __name__ == "__main__":
    unittest.main()
