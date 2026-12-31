"""Localized labels for the r54 standalone title screen and its own dialogs.

The offline title draws some strings directly, outside TextManager. Keep
the hit-test metadata, player names, file operations and report logic intact.
"""
from __future__ import annotations

import re


# (address of ADD, destination register, literal address, expected text, translated display)
# The instruction immediately preceding each ADD establishes the literal's page.
DRAW_LABELS = (
    (0x0422b3a0, 1, 0x0425054b, "New save", "新建存档"),
    (0x0422b4bc, 1, 0x04253e1f, "Bug Report", "问题反馈"),
    (0x0422b738, 1, 0x04246126, "Manage save", "管理存档"),
    (0x041e2cb8, 8, 0x0424ca68, "Cancel", "取消"),
    (0x041e2cc4, 9, 0x0424a1fb, "Working...", "处理中……"),
    (0x041e2d9c, 0, 0x042557a9, "Save management", "存档管理"),
    (0x041e2f88, 0, 0x042495de, "Rename save", "重命名存档"),
    (0x041e31d0, 1, 0x042424d2, "Rename", "重命名"),
    (0x03f1b668, 1, 0x04253e1f, "Bug Report", "问题反馈"),
    (0x03f1b678, 1, 0x042520f9,
     "Your game has encountered a bug.<br><br>Send a bug report?<br>Your report includes game logs and your current save when available.",
     "游戏遇到了问题。<br><br>要发送问题报告吗？<br>报告中包含游戏日志，若有当前存档也会一并附上。"),
)


def render_label_code(encode_bytes):
    """Use only the ADD destination as scratch. SUB/CBNZ also preserve the live flags for CSEL."""
    routines = []
    for address, reg, literal, _, zh in DRAW_LABELS:
        label = f"draw_label_{address:x}"
        routines.append(f"""
{label}:
adrp x{reg}, #0x03977000
ldr x{reg}, [x{reg}, #0xb70]
cbz x{reg}, {label}_source
ldr w{reg}, [x{reg}, #0x160]
sub w{reg}, w{reg}, #2
cbnz w{reg}, {label}_source
adr x{reg}, {label}_text
b #{address+4:#x}
{label}_source:
adrp x{reg}, #{literal & ~4095:#x}
add x{reg}, x{reg}, #{literal & 4095:#x}
b #{address+4:#x}
{label}_text:
{encode_bytes(zh.encode("utf8")+bytes(1))}
.balign 4
""")
    return "".join(routines)


def bind_labels(original, patched, entries, file_offset, encode):
    for address, reg, literal, en, _ in DRAW_LABELS:
        off = file_offset(address-4, 8)
        want = encode(f"adrp x{reg}, #{literal & ~4095:#x}", address-4)
        want += encode(f"add x{reg}, x{reg}, #{literal & 4095:#x}", address)
        text = en.encode("ascii") + bytes(1)
        src = file_offset(literal, len(text))
        if original[off:off+8] != want or original[src:src+len(text)] != text:
            raise ValueError(f"Unexpected r54 display literal or instruction at {address:#x}")
        entry = entries[f"draw_label_{address:x}"]
        patched[off+4:off+8] = encode(f"b #{entry:#x}", address)


# Scope replacements to display literals within these exact methods. For
# example, "New save" is also a default filename, which must stay unchanged.
SAVE_LABELS = {
    "choices": {
        "Manage saves": "存档管理", "New save": "新建存档", "Export save": "导出存档",
        "Import save": "导入存档", "Rename save": "重命名存档", "Delete save": "删除存档",
        "Import ": "导入存档：",
    },
    "importChoices": {"New profile: ": "新建存档："},
    "perform": {
        "Save transfer": "存档传输",
        "Unable to write export. Your save has not changed.": "无法写入导出文件。原存档未变更。",
        "Save renamed": "重命名成功", "Renamed to ": "存档已重命名为：",
        "Replace ": "替换存档「", "Delete ": "删除存档「", "?": "」？",
        "Permanently delete ": "确定永久删除存档「", " and its client data?": "」及其本机数据吗？",
        " with ": "」为「", "? A recovery copy will be kept.": "」？将保留一份可用于恢复的备份。",
    },
    "publish": {
        "Save exported": "存档已导出", "Exported to Download/Exvius Saves/": "已导出至 Download/Exvius Saves/",
    },
    "onCreate": {"Save transfer": "存档传输", "Unable to open import picker": "无法打开存档选择器。"},
    "lambda$onActivityResult$2$com-exvius-local-SaveTransferActivity": {
        "Save transfer": "存档传输", "Unable to transfer save: ": "无法导入存档：",
    },
    "lambda$managementAction$0": {
        "Save transfer": "存档传输",
        "Unable to prepare export. Your save has not changed.": "无法准备导出。原存档未变更。",
        "Unable to prepare import. Your save has not changed. ": "无法准备导入。原存档未变更。",
        "Unable to finish save management. Your save has not changed. ": "存档操作失败。原存档未变更。",
    },
}

REPORT_LABELS = {
    "showStyledBugReportDialog": {
        "Bug Report": "问题反馈",
        "Reports include your description, recent logs, device details, and your campaign save when available. Send Report opens your email app. Save Log ZIP saves directly. Leave the description blank to recover your last report, if available.":
            "报告包含问题描述、近期日志和设备信息，有存档时还会附上当前存档。「发送报告」将打开邮件应用。「保存日志包」可直接保存。留空描述可尝试恢复上次报告。",
        "What went wrong? Tell us what you were doing, what happened, and what you expected instead.":
            "请说明遇到问题前的操作、实际结果以及预期结果。",
        "Describe the issue...": "请描述遇到的问题……",
        "Save Log ZIP": "保存日志包", "Send Report": "发送报告", "Cancel": "取消",
    },
    "prepare": {"Preparing report...": "正在准备报告……"},
    "failed": {"Bug Report": "问题反馈", "Close": "关闭"},
    "save": {"The document picker is unavailable. The report is retained for another attempt.":
             "文件选择器不可用。报告已保留，可稍后重试。"},
    "saveChoice": {
        "Report ready": "报告已就绪",
        "You can save the ZIP and send it to ffbeoffline@proton.me later.":
            "可以先保存ＺＩＰ文件，稍后再发至 ffbeoffline@proton.me。",
        "Save Report": "保存报告", "Close": "关闭",
    },
    "email": {"Choose email app": "选择邮件应用", "Cancel": "取消"},
    "lambda$launch$1": {"Unable to open Bug Report": "无法打开问题反馈。"},
    "lambda$onActivityResult$15$com-exvius-local-BugReportActivity": {"Report saved": "报告已保存。"},
    "lambda$onActivityResult$16$com-exvius-local-BugReportActivity": {
        "Unable to save. The report is retained for another attempt.": "无法保存。报告已保留，可稍后重试。"},
    "lambda$onActivityResult$17$com-exvius-local-BugReportActivity": {"Destination unavailable": "保存位置不可用。"},
    "lambda$prepare$7$com-exvius-local-BugReportActivity": {
        "Unable to prepare report. Game data has not changed.": "无法准备报告。游戏数据未变更。"},
}


def localize_literals(source, labels):
    """Switch only immediate UI strings. The original destination register is overwritten on both paths."""
    method = ""
    expected = {(m, original) for m, items in labels.items() for original in items}
    found = set()
    lines = []
    for line in source.splitlines(keepends=True):
        if line.startswith(".method "):
            method = line.split("(", 1)[0].split()[-1]
        elif line.startswith(".end method"):
            method = ""
        match = re.fullmatch(r'    const-string ([pv]\d+), "([^"\\]*)"', line.rstrip("\r\n"))
        if match and (method, match[2]) in expected:
            reg, original = match.groups()
            if (method, original) in found:
                raise ValueError(f"Ambiguous offline label in {method}")
            found.add((method, original))
            translated = labels[method][original]
            label = f":ffbe_zh_caption_{len(found)}"
            if label in source or re.search(r'["\\\r\n]', translated):
                raise ValueError("Invalid offline UI literal")
            lines.append(f"""    invoke-static {{}}, Lcom/exvius/local/SaveSlots;->simplifiedChineseUi()Z
    move-result {reg}
    if-eqz {reg}, {label}_en
    const-string {reg}, "{translated}"
    goto {label}_done
    {label}_en
{line}    {label}_done
""")
        else:
            lines.append(line)
    if found != expected:
        raise ValueError(f"Review missing offline captions: {sorted(expected-found)}")
    return "".join(lines)


def localize_offline_dialogs(launcher):
    for activity, group in (("SaveTransferActivity", SAVE_LABELS), ("BugReportActivity", REPORT_LABELS)):
        path = launcher / (activity + ".smali")
        path.write_text(localize_literals(path.read_text(encoding="utf-8"), group), encoding="utf-8")
