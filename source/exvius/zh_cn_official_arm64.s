// r54 TextManager::getText calls the stock resolver and then applies its
// offline overrides. Keep those overrides, substituting only F_TEXT_TEXT_EN
// keys placed at the beginning of the validated display catalog.
official_main_text:
stp x0, x30, [sp, #-16]!
bl find_options_text
cbz x0, original_main_text
adrp x9, #@MAIN_UI_PAGE@
add x9, x9, #@MAIN_UI_OFFSET@
cmp x0, x9
b.hs original_main_text
ldr x30, [sp, #8]
add sp, sp, #16
ret
original_main_text:
ldp x0, x30, [sp], #16
b #0x01a34728

// getFormattedText builds a va_list from the original arguments. Translate
// its format using the key held in x20, preserving the buffer and all args.
official_formatted_text:
stp x0, x30, [sp, #-48]!
stp x1, x2, [sp, #16]
str x3, [sp, #32]
mov x1, x20
bl find_options_text
ldp x1, x2, [sp, #16]
cbz x0, format_as_before
adrp x9, #@MAIN_UI_PAGE@
add x9, x9, #@MAIN_UI_OFFSET@
cmp x0, x9
b.hs format_as_before
ldrb w9, [x0]
ldr x10, [x0, #16]
tst w9, #1
csinc x2, x10, x0, ne
format_as_before:
ldr x3, [sp, #32]
ldp x0, x30, [sp], #48
b #0x0134ce60
