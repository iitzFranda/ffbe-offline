import unittest

from keystone import KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN, Ks

from build_zh_cn_preview import assemble, assemble_block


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
