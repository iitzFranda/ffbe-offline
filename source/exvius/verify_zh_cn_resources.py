"""Check a locally built r54 Chinese APK against its display inputs and previous release."""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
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


def check_story(current, previous, source):
    names = current.namelist()
    require(len(names) == len(set(names)), "Duplicate entries in the story archive")
    earlier = set(previous.namelist())
    require(BATTLE_TABLE in earlier and earlier <= set(names), "Missing previous story or battle data")
    for key in earlier:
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
            scenes, added = check_story(current, previous, original)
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
            "scene_rows": scene_rows,
            "frames": frames, "verified_pixel_buffers": frames * 2}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("apk", "previous", "inputs", "options", "navigation", "npc-names", "unit-ui"):
        parser.add_argument("--"+option, type=Path, required=True)
    print(json.dumps(verify(parser.parse_args()), indent=2))
