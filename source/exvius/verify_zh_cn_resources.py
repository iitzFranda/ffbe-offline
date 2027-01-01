"""Check a locally built r54 Chinese APK against its display inputs and previous release."""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import struct
import tarfile
from zipfile import ZipFile
import zlib

from build_zh_cn_preview import (
    BATTLE_TABLE, LIB_ENTRY, MAX_UI_FRAMES, MAX_UI_TILE_BYTES, encode_catalog, official_layout, read_scene_rows,
)


FRAME = struct.Struct("<4f2H5IQ")
COUNTS = struct.Struct("<II")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_frames(blob, start, archive):
    """Compare decoded pixels, allowing zlib versions to differ across build hosts."""
    frames = json.loads(archive.read("frames.json"))
    official_layout(frames)
    require(0 < len(frames) <= MAX_UI_FRAMES, "Unexpected UI frame count")
    require(COUNTS.unpack_from(blob, start) == (len(frames), 1), "Missing compressed UI table")
    cursor = start + COUNTS.size + len(frames) * FRAME.size
    for index, (name, info) in enumerate(sorted(frames.items())):
        entry = FRAME.unpack_from(blob, start + COUNTS.size + index * FRAME.size)
        width, height = info["rect"][2:]
        size = width * height * 4
        require(entry[:4] == tuple(info["rect"]) and entry[4:6] == tuple(info["atlas"])
                and not any(entry[9:]), "Changed UI geometry or state: " + name)
        label = name.encode("ascii") + b"\0"
        require(start + entry[6] == cursor and blob.startswith(label, cursor), "Incorrect frame key: " + name)
        cursor += len(label)
        for lang, offset in zip(("en", "cn"), entry[7:9]):
            member = f"{lang}/{name}.rgba"
            require(start + offset == cursor, "Unexpected pixel offset: " + member)
            length, inflated = COUNTS.unpack_from(blob, cursor)
            cursor += COUNTS.size
            require(0 < inflated == size <= MAX_UI_TILE_BYTES and cursor+length <= len(blob)
                    and archive.getinfo(member).file_size == size, "Invalid pixel length: " + member)
            decoder = zlib.decompressobj()
            pixels = decoder.decompress(blob[cursor:cursor+length], size+1)
            require(decoder.eof and not decoder.unused_data and pixels == archive.read(member),
                    "Incorrect UI pixels: " + member)
            cursor += length
    require(cursor == len(blob), "Unexpected bytes following the UI table")
    return len(frames)


def check_text(blob, paths, shared):
    catalog = dict(shared)
    for path in paths:
        for key, text in json.loads(path.read_text(encoding="utf8")).items():
            require(catalog.setdefault(key, text) == text, "Conflicting translations: " + key)
    index, rows = encode_catalog(catalog, shared)
    pos = blob.find(rows[:128])
    require(pos >= len(index) and blob.startswith(index, pos-len(index)) and blob.startswith(rows, pos),
            "The compiled text directory or payload differs from the input")
    return len(catalog), (pos+len(rows)+7) & ~7


def battle_shape(op, command):
    """Only the name and visible text may change in a localized command."""
    if op == "31":
        item = re.fullmatch(r'([0-9#&]+,)"([^"]+)"(,[-0-9,#]+)', command)
        if item:
            return "support", item[1], item[2].count("#"), item[3]
    if op in ("1", "2"):
        item = re.fullmatch(r'(\d+),("[^"]*"|[^,"]*),"(.*)"(,.*|)', command)
        if item:
            return "talk", item[1], bool(item[2].strip(' "')), item[4]
        fields = command.split(",")
        if (len(fields) in (3, 4, 5) and fields[0].isdecimal()
                and fields[2] and not fields[2].isdecimal() and '"' not in command
                and (len(fields) == 3 or fields[-1] == "1")
                and (len(fields) != 5 or fields[2] == fields[3])):
            return "plain", fields[0], bool(fields[1].strip()), len(fields)
    return "constant", command


def check_battle(previous, current):
    field, token = "P_COMMAND_PARAM_LOCAL", "~ZH_CN~"
    before, after = previous.splitlines(keepends=True), current.splitlines(keepends=True)
    require(len(before) == len(after) > 0, "Battle row count changed")
    for i, (a, b) in enumerate(zip(before, after), 1):
        old, new = json.loads(a), json.loads(b)
        left, right = old.pop(field).split("^"), new.pop(field).split("^")
        require(old == new, f"Changed battle condition, flag or opcode on row {i}")
        require(len(left) == len(right) == 2 and left[0] == left[1] and right[0] == right[1],
                f"Unexpected languages on battle row {i}")
        en, _, zh = left[0].partition(token)
        source, _, updated = right[0].partition(token)
        require(en == source and token not in updated, f"English battle command changed on row {i}")
        prior, final = (zh or en).split("|"), (updated or source).split("|")
        ops = old["P_COMMAND"].split(":")
        require(len(prior) == len(final) == len(en.split("|")) <= len(ops), f"Changed command count on row {i}")
        for op, cmd, revised in zip(ops, prior, final):
            require(cmd == revised or battle_shape(op, cmd) == battle_shape(op, revised),
                    f"Non-text battle parameter changed on row {i}")
    return len(before)


def check_story(current, previous, source, battle=None):
    names = current.namelist()
    require(len(names) == len(set(names)), "Duplicate entries in the story archive")
    earlier = set(previous.namelist())
    require(BATTLE_TABLE in earlier and earlier <= set(names), "Missing previous story or battle data")
    for key in earlier:
        if key == BATTLE_TABLE and battle is not None:
            require(current.read(key) == battle, "Different battle content from reviewed input")
            check_battle(previous.read(key), battle)
            continue
        require(current.read(key) == previous.read(key), "Unexpected change to " + key)
    expected = {BATTLE_TABLE}
    for entry in source:
        if entry.isdir() or entry.name == "report.json":
            continue
        key = "native/" + entry.name
        require(entry.isfile() and key not in expected, "Unexpected scene member: " + key)
        with source.extractfile(entry) as data:
            require(current.read(key) == data.read(), "Different scene content: " + key)
        expected.add(key)
    require(set(names) == expected, "Extra story files in the APK")
    return len(names) - 1, len(names) - len(earlier)


def verify(args):
    root = args.inputs
    with ZipFile(args.apk) as apk, ZipFile(args.previous) as old:
        require(apk.testzip() is None, "Damaged APK")
        manifest = apk.read("assets/preview-data-manifest.json")
        require(old.read("assets/preview-data-manifest.json") == manifest, "Changed resource manifest")
        data = json.loads(manifest)
        require(data["revision"] == 54 and "app" not in data, "Expected the standalone r54 manifest")
        pages = json.loads(apk.read("assets/quest-details.json"))
        require(pages == json.loads((root / "quest-details.json").read_text(encoding="utf8")),
                "Wrong quest payload")
        prior = json.loads(old.read("assets/quest-details.json"))
        require(all(pages["en"].get(k) == v for k, v in prior["en"].items()), "English quest text changed")
        require(all(k in pages["zh-CN"] or v == "N/A" for k, v in pages["en"].items()),
                "Missing Chinese quest detail")
        with (ZipFile(BytesIO(apk.read("assets/story-preview.zip"))) as current,
              ZipFile(BytesIO(old.read("assets/story-preview.zip"))) as previous,
              tarfile.open(root / "official-story.tar") as original):
            path = root / "r54-battle.dat"
            battle = path.read_bytes() if path.is_file() else None
            scenes, added = check_story(current, previous, original, battle)
        blob = apk.read(LIB_ENTRY)
        shared = json.loads((root / "official-ui.json").read_text(encoding="utf8"))
        paths = [args.options, args.navigation, args.unit_ui, args.npc_names, root / "mst-text.json"]
        rows = root / "scene-rows.json"
        scene_rows = 0
        if rows.exists():
            scene_rows = len(read_scene_rows(rows))
            paths.append(rows)
        labels, start = check_text(blob, paths, shared)
        with ZipFile(root / "official-captions.zip") as archive:
            frames = check_frames(blob, start, archive)
    sha = hashlib.sha256()
    with args.apk.open("rb") as source:
        for block in iter(lambda: source.read(4 << 20), b""):
            sha.update(block)
    return {"sha256": sha.hexdigest(), "packs": len(data["packs"]), "scenes": scenes,
            "added_scenes": added, "quest_entries": len(pages["zh-CN"]), "labels": labels - scene_rows,
            "scene_rows": scene_rows, "reviewed_battle_rows": len(battle.splitlines()) if battle else 0,
            "frames": frames, "verified_pixel_buffers": frames * 2}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("apk", "previous", "inputs", "options", "navigation", "npc-names", "unit-ui"):
        parser.add_argument("--"+option, type=Path, required=True)
    print(json.dumps(verify(parser.parse_args()), indent=2))
