"""Build a locally signed v0.1.93 APK for testing Simplified Chinese Options."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import zipfile

from keystone import KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN, Ks


APK_HASH = 'e839a805b8736d8a529ac3d0c3d7ddf535b23aa2ead5a9639d1461b30862602e'
LIB_HASH = 'dc5ca54ba0fce486b52a2367aaf73a7d04ef6c69e269dcbc3b9baabc20f8d2aa'
LIB_ENTRY = 'lib/arm64-v8a/libgame.so'
ASSEMBLY = Path(__file__).with_name('zh_cn_preview_arm64.s')
OPTIONS_ASSEMBLY = Path(__file__).with_name('zh_cn_options_arm64.s')
PREVIEW_LABEL = '简体中文'.encode('utf-8') + b'\0'
LANGUAGE_KEY_OFFSET = 0x03dbf7a9
LANGUAGE_LIST_OFFSET = LANGUAGE_KEY_OFFSET + 0x50
PROGRAM_HEADER = struct.Struct('<IIQQQQQQ')
GAME_SCENE_GET_TEXT = 0x0132ec50
GAME_SPRITE_FROM_FRAME = 0x0130c340
LAYOUT_SPRITE_FROM_FRAME = 0x0130c080
LAYOUT_SPRITE_FROM_NAME = 0x01344130
OPTIONS_CODE_RANGES = (
    (0x02321784, 0x023222d8),  # Download notification settings popup.
    (0x0232269c, 0x0233f934),  # Language dialogs and Options scene.
)
OPTIONS_ENTRY_LABELS = (
    'options_get_text', 'options_language_notice', 'options_sprite',
    'options_batch_frame', 'options_batch_named', 'options_back_sprite', 'options_account_label',
)


def assemble(assembler, source, address):
    code, _ = assembler.asm(source, address)
    return bytes(code)


def read_assembly(path):
    return '\n'.join(line.split('//', 1)[0] for line in path.read_text(encoding='utf-8').splitlines())


def byte_directive(data):
    return '\n'.join('.byte ' + ', '.join(str(byte) for byte in data[start:start + 24])
                     for start in range(0, len(data), 24))


def options_catalog(path):
    if path is None:
        return {}
    text = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(text, dict) or not text:
        raise ValueError('The Options catalog must be a nonempty JSON object')
    for key, value in text.items():
        if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.]{0,95}', key):
            raise ValueError(f'Invalid Options text key: {key}')
        if not isinstance(value, str) or not value or '\0' in value or len(value.encode('utf-8')) > 1024:
            raise ValueError(f'Invalid Options text value for {key}')
    notice = text.get('LANGUAGE_NOTICE')
    if notice is not None and (notice.count('%s') != 1 or '%' in notice.replace('%s', '')
                               or len(notice.encode('utf-8')) > 256):
        raise ValueError('LANGUAGE_NOTICE must contain exactly one %s language placeholder')
    return text


def encode_catalog(text):
    rows = bytearray()
    for key, value in sorted(text.items()):
        key_bytes = key.encode('ascii')
        value_bytes = value.encode('utf-8')
        rows.extend(struct.pack('<HH', len(key_bytes), len(value_bytes)))
        rows.extend(key_bytes + value_bytes + b'\0')
    rows.extend(b'\0\0')
    return byte_directive(rows)


def options_call_sites(library, targets):
    # Patch call sites within the settings screens because other screens use
    # many of the same text keys and sprite names.
    for start, end in OPTIONS_CODE_RANGES:
        for offset, (word,) in enumerate(struct.iter_unpack('<I', library[start:end])):
            if word >> 26 != 0b100101:
                continue
            address = start + offset * 4
            displacement = ((word & 0x03ffffff) ^ 0x02000000) - 0x02000000
            target = address + displacement * 4
            if target in targets:
                yield address, targets[target]


def patch_library(original, options_text=None):
    if hashlib.sha256(original).hexdigest() != LIB_HASH:
        raise ValueError('The native library differs from the supported v0.1.93 build')

    assembler = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
    phoff = struct.unpack_from('<Q', original, 0x20)[0]
    entsize, count = struct.unpack_from('<HH', original, 0x36)
    load_headers = [phoff + i * entsize for i in range(count)]
    code_header = next(offset for offset in load_headers if PROGRAM_HEADER.unpack_from(original, offset)[:4] ==
                       (1, 5, 0x0399c000, 0x03f10000))
    _, _, file_start, virtual_start, _, file_size, mem_size, _ = PROGRAM_HEADER.unpack_from(original, code_header)
    if mem_size != file_size:
        raise ValueError('Unexpected memory-only area in the executable segment')
    patch_file = file_start + file_size
    patch_virtual = virtual_start + file_size
    patched = bytearray(original)
    source = read_assembly(ASSEMBLY).replace('@SIMPLIFIED_LABEL@', byte_directive(PREVIEW_LABEL))
    if options_text:
        state_header = next(offset for offset in load_headers if PROGRAM_HEADER.unpack_from(original, offset)[:4] ==
                            (1, 6, 0x03de4000, 0x04710000))
        _, _, _, state_start, _, _, state_size, _ = PROGRAM_HEADER.unpack_from(original, state_header)
        state_address = (state_start + state_size + 7) & ~7
        # An initialization guard followed by one 24-byte libc++ string per key.
        state_end = state_address + 8 + 24 * len(options_text)
        struct.pack_into('<Q', patched, state_header + 40, state_end - state_start)
        source = source.replace('@OPTIONS_ENTRIES@', '\n'.join(f'b {name}' for name in OPTIONS_ENTRY_LABELS))
        source = source.replace('@OPTIONS_INITIALIZE@', 'bl initialize_options_text')
        options_source = (read_assembly(OPTIONS_ASSEMBLY)
                          .replace('@OPTIONS_STATE_PAGE@', hex(state_address & ~0xfff))
                          .replace('@OPTIONS_STATE_OFFSET@', hex(state_address & 0xfff)))
        options_code, catalog_label, options_data = options_source.partition('\noptions_catalog:')
        source = source.replace('@OPTIONS_CODE@', options_code)
        options_data = options_data.replace('@OPTIONS_CATALOG@', encode_catalog(options_text))
        source = source.replace('@OPTIONS_DATA@', catalog_label + options_data)
    else:
        for placeholder in ('@OPTIONS_ENTRIES@', '@OPTIONS_INITIALIZE@', '@OPTIONS_CODE@', '@OPTIONS_DATA@'):
            source = source.replace(placeholder, '')
    blob = assemble(assembler, source, patch_virtual)
    end = patch_file + len(blob)
    following_segment = min(PROGRAM_HEADER.unpack_from(original, offset)[2] for offset in load_headers
                            if PROGRAM_HEADER.unpack_from(original, offset)[2] > file_start)
    if end > following_segment or any(original[patch_file:end]):
        raise ValueError('The native preview does not fit in the executable segment padding')

    patched[patch_file:end] = blob
    struct.pack_into('<QQ', patched, code_header + 32, file_size + len(blob), mem_size + len(blob))

    entries = [
        (0x01a6138c, 'bl #0x01344ae0', 'bl', 'register Simplified Chinese'),
        (0x01a3e204, 'bl #0x013235a0', 'bl', 'use English preview resources'),
        (0x02323eec, 'bl #0x0130af10', 'bl', 'draw the preview button'),
        (0x0232269c, 'sub sp, sp, #0x1b0', 'b', 'label the confirmation dialog'),
        (0x023260f0, 'blr x8', 'bl', 'label the current language in Options'),
    ]
    for index, (address, instruction, branch, purpose) in enumerate(entries):
        old = assemble(assembler, instruction, address)
        if original[address:address + 4] != old:
            raise ValueError(f'Unexpected instruction for {purpose} at {address:#x}')
        destination = patch_virtual + index * 4
        patched[address:address + 4] = assemble(assembler, f'{branch} #{destination:#x}', address)

    if options_text:
        options_entries = {name: patch_virtual + index * 4
                           for index, name in enumerate(OPTIONS_ENTRY_LABELS, start=len(entries))}
        targets = {GAME_SCENE_GET_TEXT: 'options_get_text', GAME_SPRITE_FROM_FRAME: 'options_sprite',
                   LAYOUT_SPRITE_FROM_FRAME: 'options_batch_frame', LAYOUT_SPRITE_FROM_NAME: 'options_batch_named'}
        for address, name in options_call_sites(original, targets):
            patched[address:address + 4] = assemble(assembler, f'bl #{options_entries[name]:#x}', address)
        specific_sites = [
            (0x01e8064c, 'bl', LAYOUT_SPRITE_FROM_NAME, 'options_back_sprite'),
            (0x01e80698, 'bl', LAYOUT_SPRITE_FROM_NAME, 'options_back_sprite'),
            (0x0233e9c8, 'b', LAYOUT_SPRITE_FROM_NAME, 'options_batch_named'),
            (0x0233e664, 'bl', GAME_SCENE_GET_TEXT, 'options_account_label'),
        ]
        if 'LANGUAGE_NOTICE' in options_text:
            specific_sites.append((0x02322c0c, 'bl', 0x01375d10, 'options_language_notice'))
        for address, branch, target, name in specific_sites:
            old = assemble(assembler, f'{branch} #{target:#x}', address)
            if original[address:address + 4] != old:
                raise ValueError(f'Unexpected Options instruction at {address:#x} for {name}')
            patched[address:address + 4] = assemble(assembler, f'{branch} #{options_entries[name]:#x}', address)

    language_key = b'P_GS_ACTIVE_LANGUAGES\0'
    if original[LANGUAGE_KEY_OFFSET:LANGUAGE_KEY_OFFSET + len(language_key)] != language_key:
        raise ValueError('The embedded language list key was not found')
    languages = b'en:zh-CN\0'
    prior_value = b'en\0'.ljust(len(languages), b'\0')
    if original[LANGUAGE_LIST_OFFSET:LANGUAGE_LIST_OFFSET + len(languages)] != prior_value:
        raise ValueError('Unexpected bytes in the embedded language list')
    patched[LANGUAGE_LIST_OFFSET:LANGUAGE_LIST_OFFSET + len(languages)] = languages
    return patched


def apk_signing_entry(name):
    directory, _, filename = name.upper().rpartition('/')
    return directory == 'META-INF' and (filename == 'MANIFEST.MF' or filename.endswith(('.SF', '.RSA', '.DSA', '.EC')))


def build_apk(args):
    if hashlib.sha256(args.apk.read_bytes()).hexdigest() != APK_HASH:
        raise ValueError('Supply the published Exvius Offline v0.1.93 APK')
    if args.apk.resolve() == args.output.resolve():
        raise ValueError('Choose a separate output path for the preview APK')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    text = options_catalog(args.options_text)
    zipalign = args.build_tools / ('zipalign.exe' if os.name == 'nt' else 'zipalign')
    apksigner = args.build_tools / 'lib' / 'apksigner.jar'
    password = 'env:FFBE_PREVIEW_SIGNING_PASSWORD'
    with tempfile.TemporaryDirectory(dir=args.output.parent) as temporary:
        staging = Path(temporary)
        unaligned = staging / 'unaligned.apk'
        aligned = staging / 'aligned.apk'
        signed = staging / 'signed.apk'
        with zipfile.ZipFile(args.apk) as source, zipfile.ZipFile(unaligned, 'w') as output:
            for member in source.infolist():
                if apk_signing_entry(member.filename):
                    continue
                contents = source.read(member)
                if member.filename == LIB_ENTRY:
                    contents = patch_library(contents, text)
                output.writestr(member, contents)
        subprocess.run([zipalign, '-P', '16', '4', unaligned, aligned], check=True)
        sign = [args.java, '-jar', apksigner, 'sign', '--ks', args.keystore, '--ks-key-alias', args.key_alias,
                '--ks-pass', password, '--key-pass', password, '--v4-signing-enabled', 'false',
                '--out', signed, aligned]
        subprocess.run(sign, check=True)
        subprocess.run([args.java, '-jar', apksigner, 'verify', signed], check=True)
        signed.replace(args.output)
    print(args.output.resolve())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--build-tools', type=Path, required=True)
    parser.add_argument('--keystore', type=Path, required=True)
    parser.add_argument('--key-alias', required=True)
    parser.add_argument('--options-text', type=Path, help='Simplified Chinese Options translation catalog')
    parser.add_argument('--java', default='java', help='Path to Java used by apksigner')
    args = parser.parse_args()
    if not os.environ.get('FFBE_PREVIEW_SIGNING_PASSWORD'):
        parser.error('Set FFBE_PREVIEW_SIGNING_PASSWORD to the password for the local test key')
    build_apk(args)


if __name__ == '__main__':
    main()
