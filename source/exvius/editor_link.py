"""Only the reviewed r54 Chinese release exposes the isolated local editor provider."""

from pathlib import Path
import hashlib
import struct
import zipfile


EDITOR_PACKAGE = 'dev.fangda.lapiseditor'
PROVIDER = 'com.exvius.local.EditorProvider'
AUTHORITY = 'com.exvius.offline.zhcn.editor'
LIMITS_HASH = '7ab356e6b7b5f2cccb23355999cc4fa2461b8e3d2a4d80a3fa6c6228a79eebcc'
LEVELS_HASH = 'f7191fd7cb73371c9b8d0e6b0e095b1d4387a0b0afb8a067bf0675562d6f0a08'


def editor_tables(catalog: Path):
    """Use exactly the editor's caps and XP curves. Do not copy names, icons or user data."""
    with zipfile.ZipFile(catalog) as archive:
        levels = archive.read('levels.tsv')
        rows = []
        for line in archive.read('catalog.tsv').decode('utf-8').splitlines():
            kind, number, _, _, cap, curve, _, _ = line.split('\t')
            rows.append(f'{kind}\t{number}\t{cap}\t{curve}\n')
    limits = ''.join(rows).encode('utf-8')
    if (hashlib.sha256(limits).hexdigest() != LIMITS_HASH
            or hashlib.sha256(levels).hexdigest() != LEVELS_HASH):
        raise ValueError('Expected the reviewed r54 editor limits and levels')
    return {'assets/editor/limits.tsv': limits, 'assets/editor/levels.tsv': levels}


def editor_manifest(xml: bytes) -> bytes:
    """Add one package query and a new provider without exporting the game's private providers.

    Only called after checking the upstream APK hash. Append UTF-16 strings so all existing
    attribute IDs, resource references and string indices in the compiled manifest are stable.
    """
    if len(xml) < 36 or struct.unpack_from('<HHI', xml) != (3, 8, len(xml)):
        raise ValueError('Unexpected binary Android manifest')
    kind, header, size, count, styles, flags, strings, style_off = struct.unpack_from('<HH6I', xml, 8)
    if (kind, header, styles, flags, strings, style_off) != (1, 28, 0, 0, 28 + 4 * count, 0):
        raise ValueError('Unexpected manifest string pool')
    offsets = list(struct.unpack_from(f'<{count}I', xml, 8 + header))
    data = bytearray(xml[8 + strings:8 + size])
    names = []
    for start in offsets:
        length, = struct.unpack_from('<H', data, start)
        names.append(data[start + 2:start + 2 + 2 * length].decode('utf-16-le'))
    for text in (EDITOR_PACKAGE, PROVIDER, AUTHORITY):
        if text in names:
            raise ValueError('Unexpected preexisting editor component')
        names.append(text)
        offsets.append(len(data))
        data.extend(struct.pack('<H', len(text)) + text.encode('utf-16-le') + b'\0\0')
    data.extend(bytes(-len(data) % 4))
    new_start = header + 4 * len(offsets)
    pool = struct.pack('<HH6I', 1, header, new_start + len(data), len(offsets), 0, 0, new_start, 0)
    pool += struct.pack(f'<{len(offsets)}I', *offsets) + data
    none = 0xffffffff
    namespace = names.index('http://schemas.android.com/apk/res/android')

    def element(tag, attrs):
        node = names.index(tag)
        start = struct.pack('<HH5I6H', 0x102, 16, 36 + len(attrs)*20, 0, none, none, node,
                            20, 20, len(attrs), 0, 0, 0)
        for name, value in attrs:
            raw, tag_type, typed = (none, 0x12, none) if value is True else (names.index(value), 3, names.index(value))
            start += struct.pack('<IIIHBBI', namespace, names.index(name), raw, 8, 0, tag_type, typed)
        return start + struct.pack('<HH5I', 0x103, 16, 24, 0, none, none, node)

    additions = {
        'queries': element('package', [('name', EDITOR_PACKAGE)]),
        'application': element('provider', [('name', PROVIDER), ('exported', True),
                                            ('process', ':save_restart'), ('authorities', AUTHORITY)]),
    }
    sections = bytearray(pool)
    pos = 8 + size
    while pos < len(xml):
        chunk, _, length = struct.unpack_from('<HHI', xml, pos)
        if length < 8 or pos + length > len(xml):
            raise ValueError('Invalid manifest node')
        if chunk == 0x103:
            index, = struct.unpack_from('<I', xml, pos + 20)
            sections.extend(additions.pop(names[index], b''))
        sections.extend(xml[pos:pos+length])
        pos += length
    if additions:
        raise ValueError('Missing application or queries in r54 manifest')
    return struct.pack('<HHI', 3, 8, len(sections)+8) + sections
