// Construct the catalog's std::string objects once. Return stable references
// from the same ABI used by the game's text manager.
initialize_options_text:
stp x29, x30, [sp, #-48]!
mov x29, sp
stp x19, x20, [sp, #16]
str x21, [sp, #32]
adrp x19, #@OPTIONS_STATE_PAGE@
add x19, x19, #@OPTIONS_STATE_OFFSET@
mov x0, x19
bl #0x01329b00
cbz w0, options_initialized
adrp x20, #@UI_CATALOG_PAGE@
add x20, x20, #@UI_CATALOG_OFFSET@
add x21, x19, #8
initialize_options_row:
ldrh w8, [x20]
cbz w8, release_options_guard
ldrh w9, [x20, #2]
add x1, x20, #4
add x1, x1, x8
add x20, x1, x9
add x20, x20, #1
mov x0, x21
bl #0x01334aa0
add x21, x21, #24
b initialize_options_row
release_options_guard:
mov x0, x19
bl #0x01382dd0
options_initialized:
ldr x21, [sp, #32]
ldp x19, x20, [sp, #16]
ldp x29, x30, [sp], #48
ret

options_get_text:
stp x0, x30, [sp, #-16]!
bl find_options_text
cbnz x0, return_options_text
ldp x0, x30, [sp], #16
b #0x0132ec50
return_options_text:
ldr x30, [sp, #8]
add sp, sp, #16
ret

// The shared top bar and sort utilities call TextManager directly.
options_text_manager:
stp x0, x30, [sp, #-16]!
bl find_options_text
cbnz x0, return_options_text
ldp x0, x30, [sp], #16
b #0x0137ca80

npc_name_lookup:
stp x0, x30, [sp, #-16]!
bl find_options_text
cbnz x0, return_options_text
ldp x0, x30, [sp], #16
b #0x01326670

mst_text_lookup:
stp x0, x30, [sp, #-16]!
bl find_options_text
cbnz x0, return_options_text
ldp x0, x30, [sp], #16
stp x29, x30, [sp, #-0x20]!
b #0x041b9580

// x1 points to the lookup key. Leave it intact for the original call on a miss.
find_options_text:
cbz x1, no_options_text
adrp x9, #0x03977000
ldr x9, [x9, #0xb70]
ldr w9, [x9, #0x160]
cmp w9, #2
b.ne no_options_text
adrp x13, #@OPTIONS_STATE_PAGE@
add x13, x13, #@OPTIONS_STATE_OFFSET@
ldarb w9, [x13]
tbz w9, #0, no_options_text
add x13, x13, #8
ldrb w9, [x1]
tbnz w9, #0, long_options_key
lsr w10, w9, #1
add x11, x1, #1
b hash_options_key
long_options_key:
ldp x10, x11, [x1, #8]
hash_options_key:
cbz x10, no_options_text
movz x14, #0x2325
movk x14, #0x8422, lsl #16
movk x14, #0x9ce4, lsl #32
movk x14, #0xcbf2, lsl #48
movz x15, #0x1b3
movk x15, #0x100, lsl #32
mov x16, xzr
hash_options_byte:
ldrb w9, [x11, x16]
eor x14, x14, x9
mul x14, x14, x15
add x16, x16, #1
cmp x16, x10
b.lo hash_options_byte
adrp x12, #@UI_INDEX_PAGE@
add x12, x12, #@UI_INDEX_OFFSET@
ldr w16, [x12], #8
mov w15, wzr
find_options_key:
cmp w15, w16
b.hs no_options_text
add w17, w15, w16
lsr w17, w17, #1
add x9, x12, x17, lsl #4
ldr x0, [x9]
cmp x0, x14
b.eq check_options_key
csel w16, w17, w16, hi
csinc w15, w15, w17, hi
b find_options_key
check_options_key:
ldp w14, w15, [x9, #8]
adrp x12, #@UI_CATALOG_PAGE@
add x12, x12, #@UI_CATALOG_OFFSET@
add x12, x12, x14
ldrh w9, [x12]
cmp x10, x9
b.ne no_options_text
add x12, x12, #4
mov x16, xzr
compare_options_key:
ldrb w9, [x11, x16]
ldrb w17, [x12, x16]
cmp w9, w17
b.ne no_options_text
add x16, x16, #1
cmp x16, x10
b.lo compare_options_key
add x15, x15, x15, lsl #1
add x0, x13, x15, lsl #3
ret
no_options_text:
mov x0, xzr
ret

// The confirmation prompt uses a formatted lookup instead of GameScene::getText.
options_language_notice:
sub sp, sp, #0x230
add x14, sp, #0x200
stp x8, x2, [x14]
stp x29, x30, [x14, #16]
str x0, [x14, #32]
add x29, x14, #16
bl find_options_text
cbz x0, original_language_notice
ldrb w9, [x0]
ldr x10, [x0, #16]
tst w9, #1
csinc x2, x10, x0, ne
ldr x3, [sp, #0x208]
mov x0, sp
mov w1, #512
bl #0x013580e0
ldr x0, [sp, #0x200]
mov x1, sp
bl #0x01334aa0
ldp x29, x30, [x29]
add sp, sp, #0x230
ret
original_language_notice:
ldr x0, [sp, #0x220]
ldp x29, x30, [x29]
add sp, sp, #0x230
b #0x01375d10

options_account_label:
// updateBindingLabel keeps the active LoginService in x21.
adrp x9, #0x03979000
ldr x9, [x9, #0xa58]
add x9, x9, #16
ldr x10, [x21]
cmp x9, x10
b.ne options_get_text
stp x0, x1, [sp, #-32]!
str x30, [sp, #16]
adr x1, options_unbound_key
bl find_options_text
ldr x30, [sp, #16]
cbnz x0, return_account_label
ldp x0, x1, [sp], #32
b options_get_text
return_account_label:
add sp, sp, #32
ret

// Sprite captions in Options use the engine's Android text renderer. Reuse
// the original caption's dimensions and keep its surrounding control intact.
options_sprite:
stp x19, x20, [sp, #-32]!
stp x29, x30, [sp, #16]
add x29, sp, #16
mov x19, x0
mov x1, x0
bl find_options_text
mov x20, x0
mov x0, x19
bl #0x0130c340
cbz x20, return_options_sprite
mov x1, x20
bl make_options_caption
return_options_sprite:
ldp x29, x30, [sp, #16]
ldp x19, x20, [sp], #32
ret

options_back_sprite:
// The shared header passes its GameScene in x19. Match the Options and
// settings dialog vtables so other scenes keep their own Back caption.
ldr x10, [x19]
sub x10, x10, #16
adrp x9, #0x03976000
ldr x9, [x9, #0xb80]
cmp x9, x10
b.eq options_batch_named
adrp x9, #0x03977000
ldr x9, [x9, #0xa18]
cmp x9, x10
b.eq options_batch_named
adrp x11, #0x0397f000
ldr x9, [x11, #0x458]
cmp x9, x10
b.eq options_batch_named
ldr x9, [x11, #0x1a0]
cmp x9, x10
b.ne native_batch_named

options_batch_named:
mov x17, xzr
adr x16, native_batch_named
b options_batch_caption
options_batch_frame:
mov x17, xzr
adr x16, native_batch_frame
b options_batch_caption
unit_layout_caption:
mov w17, #1
adr x16, native_unit_layout
b options_batch_caption
native_batch_named:
b #0x01344130
native_batch_frame:
b #0x0130c080
native_unit_layout:
b #0x013621c0

options_batch_caption:
sub sp, sp, #96
stp x29, x30, [sp, #80]
add x29, sp, #80
stp x19, x20, [sp, #64]
stp x21, x22, [sp, #48]
stp x0, x1, [sp]
mov x19, x16
// The lookup is a leaf and only uses x0 and x9-x17.
cbz x17, find_batch_caption
mov x1, x0
find_batch_caption:
bl find_options_text
mov x20, x0
ldp x0, x1, [sp]
blr x19
mov x19, x0
cbz x19, return_batch_caption
cbz x20, return_batch_caption

// A batch may render only its own atlas. Attach the text sprite alongside
// the batch within the same layer, then replace the label retained by the UI.
bl #0x019b9d70
cbz x0, return_batch_caption
mov x21, x0
bl #0x019b9d70
cbz x0, return_batch_caption
mov x22, x0
mov x0, x19
mov x1, x20
bl make_options_caption
cmp x0, x19
b.eq return_batch_caption
mov x20, x0
mov x0, x19
bl #0x02a74064
mov x1, x0
mov x0, x20
bl #0x02a7406c
mov x0, x19
bl #0x02a73e10
mov x1, x0
mov x0, x20
bl #0x02a73e18
mov x0, x21
bl #0x019b9cd4
mov w2, w0
mov x0, x22
mov x1, x20
bl #0x02a75500
mov x0, x19
bl #0x02a75558
mov x19, x20
return_batch_caption:
mov x0, x19
ldp x21, x22, [sp, #48]
ldp x19, x20, [sp, #64]
ldp x29, x30, [sp, #80]
add sp, sp, #96
ret

make_options_caption:
cbz x0, return_missing_sprite
stp x19, x20, [sp, #-48]!
str d8, [sp, #16]
stp x29, x30, [sp, #32]
add x29, sp, #32
mov x19, x0
mov x20, x1
bl #0x013391b0
scvtf s8, w0
mov x0, x19
bl #0x01358900
scvtf s1, w0
fmov s0, s8
mov x0, x20
bl create_ui_caption
cmp x0, #0
csel x0, x0, x19, ne
ldp x29, x30, [sp, #32]
ldr d8, [sp, #16]
ldp x19, x20, [sp], #48
return_missing_sprite:
ret

// The inventory refreshes its existing label after returning from the filter.
// Change the frame in place so the button retains the same label object.
inventory_refresh_caption:
stp x29, x30, [sp, #-48]!
mov x29, sp
stp x19, x20, [sp, #16]
str x1, [sp, #32]
mov x19, x0
bl find_options_text
mov x20, x0
mov x0, x19
ldr x1, [sp, #32]
bl #0x0137bc70
cbz x20, inventory_caption_done
mov x0, x19
bl #0x02a88348
cbnz x0, inventory_caption_done
mov x0, x19
mov x1, x20
bl make_options_caption
cmp x0, x19
b.eq inventory_caption_done
bl #0x02a88218
cbz x0, inventory_caption_done
mov x1, x0
mov x0, x19
bl #0x013768a0
inventory_caption_done:
ldp x19, x20, [sp, #16]
ldp x29, x30, [sp], #48
ret

// Build a centered caption with the requested width and height in points.
// x0 points to the catalog string. A rendering failure returns null.
create_ui_caption:
fcmp s0, #0.0
b.le missing_ui_caption
fcmp s1, #0.0
b.le missing_ui_caption
sub sp, sp, #96
stp x29, x30, [sp, #80]
add x29, sp, #80
stp x19, x20, [sp, #32]
str x21, [sp, #48]
stp d8, d9, [sp, #64]
mov x19, xzr
fmov s8, s0
fmov s9, s1
ldrb w8, [x0]
ldr x9, [x0, #16]
tst w8, #1
csinc x20, x9, x0, ne
mov w0, #0xa0
bl #0x013261d0
mov x21, x0
bl #0x02b16c5c
mov x0, sp
adr x1, options_caption_font
bl #0x01334aa0
stp s8, s9, [sp, #24]

// Estimate the width in twelfths of an em, with a narrower fit for ASCII.
mov x8, x20
mov w10, wzr
measure_caption:
ldrb w9, [x8], #1
cbz w9, caption_font_size
and w11, w9, #0xc0
cmp w11, #0x80
b.eq measure_caption
tst w9, #0x80
mov w9, #7
mov w11, #12
csel w9, w9, w11, eq
add w10, w10, w9
b measure_caption
caption_font_size:
scvtf s0, w10
fmov s1, #12.0
fdiv s0, s0, s1
fmov s1, #0.25
fadd s0, s0, s1
fdiv s0, s8, s0
fmov s1, #0.75
fmul s1, s9, s1
fmin s0, s0, s1
fmov s1, #22.0
fmin s0, s0, s1
mov x0, x21
mov x1, x20
mov x2, sp
add x3, sp, #24
mov w4, #1
mov w5, #1
mov w6, wzr
mov w7, wzr
bl #0x02b19804
tbz w0, #0, release_caption_texture
mov x0, x21
fmov s0, s8
fmov s1, s9
bl #0x01f208a8
mov x19, x0
release_caption_texture:
mov x0, x21
bl #0x02ae03f4
mov x0, x19
ldp x19, x20, [sp, #32]
ldr x21, [sp, #48]
ldp d8, d9, [sp, #64]
ldp x29, x30, [sp, #80]
add sp, sp, #96
ret
missing_ui_caption:
mov x0, xzr
ret

// Title buttons keep their English std::string objects unless Simplified Chinese is active.
title_localize_label:
adrp x9, #0x03977000
ldr x9, [x9, #0xb70]
ldr w9, [x9, #0x160]
cmp w9, #2
b.ne title_keep_english
adrp x9, #0x4419000
add x10, x9, #0x630
cmp x0, x10
b.eq title_manage_saves
add x10, x9, #0x648
cmp x0, x10
b.eq title_bug_report
add x10, x9, #0x660
cmp x0, x10
b.eq title_new_game
add x10, x9, #0x678
cmp x0, x10
b.eq title_continue
title_keep_english:
b #0x4228ec0
title_manage_saves:
adr x0, title_zh_manage_saves
b #0x4228ec0
title_bug_report:
adr x0, title_zh_bug_report
b #0x4228ec0
title_new_game:
adr x0, title_zh_new_game
b #0x4228ec0
title_continue:
adr x0, title_zh_continue
b #0x4228ec0

options_caption_font:
.asciz "sans-serif"
options_unbound_key:
// libc++ inline string containing 20 ASCII bytes plus its NUL terminator.
.byte 40
.asciz "Options_Account_None"
.byte 0, 0
.balign 8
title_zh_manage_saves:
.byte 24, 0xe7, 0xae, 0xa1, 0xe7, 0x90, 0x86, 0xe5, 0xad, 0x98, 0xe6, 0xa1, 0xa3, 0
.byte 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
title_zh_bug_report:
.byte 24, 0xe9, 0x97, 0xae, 0xe9, 0xa2, 0x98, 0xe5, 0x8f, 0x8d, 0xe9, 0xa6, 0x88, 0
.byte 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
title_zh_new_game:
.byte 18, 0xe6, 0x96, 0xb0, 0xe6, 0xb8, 0xb8, 0xe6, 0x88, 0x8f, 0
.byte 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
title_zh_continue:
.byte 12, 0xe7, 0xbb, 0xa7, 0xe7, 0xbb, 0xad, 0
.byte 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
