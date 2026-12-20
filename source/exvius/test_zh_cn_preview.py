import unittest

from keystone import KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN, Ks

from build_zh_cn_preview import assemble, assemble_block, standalone_identity


class SeparateInstallTests(unittest.TestCase):
    def test_package_authorities_and_launcher_are_isolated(self):
        package = 'com.exvius.offline.test'
        fields = [package + suffix for suffix in ('', '.androidx-startup', '.fileprovider',
                                                   '.save_restart', '.localgame')]
        fields.extend(['Exvius', 'Exvius Offline', 'Unrelated'])
        manifest = ('\0'.join(fields) + '\0').encode('utf-16le')
        changed = standalone_identity('AndroidManifest.xml', manifest)
        self.assertEqual(len(changed), len(manifest))
        result = changed.decode('utf-16le').split('\0')
        self.assertEqual(result[:5], [name.replace('.test', '.zhcn') for name in fields[:5]])
        self.assertIn('简中测试版', result[6])
        self.assertEqual(result[7], 'Unrelated')
        table = (package + '\0').encode('utf-16le')
        self.assertEqual(standalone_identity('resources.arsc', table),
                         'com.exvius.offline.zhcn\0'.encode('utf-16le'))
        self.assertEqual(standalone_identity('classes.dex', manifest), manifest)

    def test_unrecognized_manifest_is_not_rewritten(self):
        with self.assertRaises(ValueError):
            standalone_identity('AndroidManifest.xml', b'other')


class AssemblyTests(unittest.TestCase):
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
