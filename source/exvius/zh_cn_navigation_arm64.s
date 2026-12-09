// The Home carousel stores the card label at +0x10 and its unlock state at
// +0x30. Update the caption after the native carousel replaces the frame.
navigation_home_carousel_frame:
sub sp, sp, #112
stp x29, x30, [sp, #96]
add x29, sp, #96
stp x19, x20, [sp, #48]
stp x21, x22, [sp, #64]
stp d8, d9, [sp, #80]
mov x19, x0
bl #0x013768a0
cbz x19, return_home_banner
mov x0, x19
mov w1, #0x7f24
mov w2, #1
bl #0x02a756bc
ldrb w8, [x27, #0x30]
tbz w8, #0, return_home_banner
add x1, x27, #0x10
bl find_options_text
mov x20, x0
cbz x20, return_home_banner
ldrb w8, [x19, #0x418]
cbnz w8, return_home_banner
ldr s8, [x19, #0x410]
ldr s9, [x19, #0x414]
fcmp s8, #0.0
b.le return_home_banner
fcmp s9, #0.0
b.le return_home_banner

// Place an opaque patch inside the plate so its original lettering cannot
// show through the translucent pixels of the source artwork.
fmov s0, #0.25
fmul s1, s8, s0
fmov s0, #0.125
fmul s2, s9, s0
stp s1, s2, [sp, #24]
mov x0, x20
fmov s0, s8
fmov s1, s2
bl create_ui_caption
cbz x0, return_home_banner
mov x20, x0

mov w8, #0x0304
movk w8, #0xff03, lsl #16
str w8, [sp]
mov x0, sp
fmov s0, #0.5
fmul s0, s8, s0
ldr s1, [sp, #28]
bl #0x02a6ebdc
cbz x0, return_home_banner
mov x21, x0
ldp s0, s1, [sp, #24]
bl position_ui_caption
mov x0, x20
ldr s1, [sp, #28]
fmov s0, #2.0
fadd s1, s1, s0
fmov s0, wzr
bl position_ui_caption
bl #0x01314e10
cbz x0, return_home_banner
mov x22, x0
mov w1, #0x7f24 // Tag for the carousel's caption group.
bl #0x02a74198
mov x0, x22
mov x1, x21
bl #0x02a75510
mov x0, x22
mov x1, x20
bl #0x02a75510
mov x0, x19
mov x1, x22
bl #0x02a75510
return_home_banner:
mov x0, x19
ldp d8, d9, [sp, #80]
ldp x21, x22, [sp, #64]
ldp x19, x20, [sp, #48]
ldp x29, x30, [sp, #96]
add sp, sp, #112
ret

// Filter labels are translated while drawing the selection and its rows.
// The source group ids, labels, counts and active tab remain native.
navigation_archive_selected:
stp x19, x20, [sp, #-32]!
stp x29, x30, [sp, #16]
add x29, sp, #16
mov x19, x8
bl #0x04190ae4
mov x20, x0
mov x1, x19
bl find_options_text
cbz x0, return_archive_label
mov x1, x0
mov x0, x19
bl #0x02d5d330
return_archive_label:
mov x0, x20
ldp x29, x30, [sp, #16]
ldp x19, x20, [sp], #32
ret

navigation_archive_row:
stp x0, x30, [sp, #-16]!
bl find_options_text
cmp x0, #0
csel x1, x0, x1, ne
ldp x0, x30, [sp], #16
b #0x03fc35b4

navigation_archive_filter:
stp x0, x30, [sp, #-32]!
str x1, [sp, #16]
mov x1, x2
bl find_options_text
cmp x0, #0
csel x2, x0, x2, ne
ldr x1, [sp, #16]
ldp x0, x30, [sp], #32
b #0x041af820

// Use the lower-left origin of the parent sprite's content rectangle.
position_ui_caption:
sub sp, sp, #48
stp x29, x30, [sp, #32]
add x29, sp, #32
str x0, [sp]
stp s0, s1, [sp, #8]
str xzr, [sp, #16]
add x1, sp, #16
bl #0x02a7406c
ldp s0, s1, [sp, #8]
ldr x0, [sp]
ldp x29, x30, [sp, #32]
add sp, sp, #48
b #0x02a73e54

// The footer's stock 100x100 frames include the caption. Keep the original
// GameSprite and its hit rectangle. Crop its quad and attach a translated
// child that follows the normal/pressed sprite's visibility and position.
navigation_footer_sprite:
sub sp, sp, #64
stp x29, x30, [sp, #48]
add x29, sp, #48
stp x19, x20, [sp, #32]
str x0, [sp]
bl find_options_text
mov x20, x0
ldr x0, [sp]
bl #0x01344130
mov x19, x0
cbz x19, return_footer_sprite
cbz x20, return_footer_sprite

// Verify the stock rectangular, unrotated footer frame before cropping it.
ldrb w8, [x19, #0x418]
cbnz w8, return_footer_sprite
ldr s0, [x19, #0x410]
ldr s1, [x19, #0x414]
mov w8, #0x42c80000 // 100.0f
fmov s2, w8
fcmp s0, s2
b.ne return_footer_sprite
fcmp s1, s2
b.ne return_footer_sprite
mov x0, x20
mov w8, #0x42c80000
fmov s0, w8
fmov s1, #26.0
bl create_ui_caption
cbz x0, return_footer_sprite
mov x20, x0

mov x0, x19
bl move_ui_sprite_out_of_batch
cbz w0, return_footer_sprite

mov x0, x19
bl #0x02a740d0
ldr d0, [x0]
str d0, [sp, #24]
add x8, x19, #0x408
ldr q0, [x8]
str q0, [sp]
// Keep the upper 66 points of the atlas frame. Shift the frame offset by
// half of the removed height to preserve the icon's original position.
mov w8, #0x42840000 // 66.0f
str w8, [sp, #12]
ldr s0, [x19, #0x44c]
fmov s1, #17.0
fadd s0, s0, s1
str s0, [x19, #0x44c]
mov x0, x19
mov x1, sp
mov w2, wzr
add x3, sp, #24
bl #0x02a85c90

mov x0, x20
str xzr, [sp]
mov x1, sp
bl #0x02a7406c
mov x0, x20
fmov s0, wzr
fmov s1, #11.0
bl #0x02a73e54
mov x0, x19
mov x1, x20
bl #0x02a75510

return_footer_sprite:
mov x0, x19
ldp x19, x20, [sp, #32]
ldp x29, x30, [sp, #48]
add sp, sp, #64
ret

// Keep the sprite at the same depth when it needs children with a separate
// texture. The SpriteBatchNode can only draw sprites from its own atlas.
move_ui_sprite_out_of_batch:
stp x19, x20, [sp, #-48]!
stp x21, x22, [sp, #16]
stp x29, x30, [sp, #32]
add x29, sp, #32
mov x19, x0
bl #0x019b9d70
cbz x0, return_move_ui_sprite
mov x20, x0
bl #0x019b9d70
cbz x0, return_move_ui_sprite
mov x21, x0
mov x0, x20
bl #0x019b9cd4
mov w22, w0
mov x0, x19
bl #0x01365ca0
mov x0, x19
bl #0x02a75558
mov x0, x21
mov x1, x19
mov w2, w22
bl #0x02a75500
mov x0, x19
bl #0x02ae03f4
mov w0, #1
return_move_ui_sprite:
ldp x29, x30, [sp, #32]
ldp x21, x22, [sp, #16]
ldp x19, x20, [sp], #48
ret

// Summon changes the three stock tab frames every time the active tab changes.
// Sample a text-free strip inside the current frame to cover its English
// caption, then draw the new caption at the center of the existing tab.
navigation_summon_tab_frame:
sub sp, sp, #128
stp x29, x30, [sp, #112]
add x29, sp, #112
stp x19, x20, [sp, #64]
stp x21, x22, [sp, #80]
str x23, [sp, #96]
str x1, [sp, #24]
mov x19, x0
bl find_options_text
mov x20, x0
mov x0, x19
ldr x1, [sp, #24]
bl #0x0137bc70
str x0, [sp, #32]
cbz x20, return_summon_frame
cbz x19, return_summon_frame
ldrb w8, [x19, #0x418]
cbnz w8, return_summon_frame
ldr s0, [x19, #0x410]
ldr s1, [x19, #0x414]
mov w8, #0x435c0000 // 220.0f
fmov s2, w8
fcmp s0, s2
b.ne return_summon_frame
mov w8, #0x42800000 // 64.0f
fmov s2, w8
fcmp s1, s2
b.ne return_summon_frame

mov x0, x20
mov w8, #0x435c0000
fmov s0, w8
mov w8, #0x42000000 // 32.0f
fmov s1, w8
bl create_ui_caption
cbz x0, return_summon_frame
mov x20, x0
ldr x0, [x19, #0x368]
cbz x0, return_summon_frame
ldr s0, [x19, #0x408]
ldr s1, [x19, #0x40c]
fmov s2, #12.0
fmov s3, #19.0
fadd s0, s0, s2
fadd s1, s1, s3
fmov s2, #4.0
mov w8, #0x42000000
stp s0, s1, [sp]
str s2, [sp, #8]
str w8, [sp, #12]
mov x1, sp
bl #0x01f1fb70
cbz x0, return_summon_frame
mov x21, x0

str xzr, [sp, #16]
add x1, sp, #16
mov x0, x21
bl #0x02a7406c
mov x0, x21
mov w8, #0x42380000 // 46.0f, stretch the 4-point strip to 184 points
fmov s0, w8
bl #0x02a73d88
mov x0, x21
fmov s0, #18.0
fmov s1, #13.0
bl #0x02a73e54
mov x0, x20
add x1, sp, #16
bl #0x02a7406c
mov x0, x20
fmov s0, wzr
fmov s1, #13.0
bl #0x02a73e54

bl #0x01314e10
cbz x0, return_summon_frame
mov x22, x0
mov w23, #0x7f23 // Tag for the generated caption group.
mov w1, w23
bl #0x02a74198
mov x0, x22
mov x1, x21
bl #0x02a75510
mov x0, x22
mov x1, x20
bl #0x02a75510

mov x0, x19
mov w1, w23
bl #0x02a744c8
cbz x0, detach_summon_tab
mov x0, x19
mov w1, w23
mov w2, #1
bl #0x02a756bc
b attach_summon_caption
detach_summon_tab:
mov x0, x19
bl move_ui_sprite_out_of_batch
cbz w0, return_summon_frame
attach_summon_caption:
mov x0, x19
mov x1, x22
bl #0x02a75510

return_summon_frame:
ldr x0, [sp, #32]
ldp x19, x20, [sp, #64]
ldp x21, x22, [sp, #80]
ldr x23, [sp, #96]
ldp x29, x30, [sp, #112]
add sp, sp, #128
ret

// These calls all pass one name plus an indirect std::string result pointer.
navigation_town_confirm:
mov w9, #0
b navigation_format_name
navigation_recipe_scene:
mov w9, #1
b navigation_format_name
navigation_recipe_text:
mov w9, #2
navigation_format_name:
stp x0, x30, [sp, #-48]!
stp x1, x2, [sp, #16]
stp x8, x9, [sp, #32]
bl find_options_text
cbz x0, stock_name_format
ldr w9, [sp, #40]
cbz w9, localized_name_format

// Missing item translations retain the complete English recipe title.
// U+3400 through U+9FFF have UTF-8 lead bytes E3 through E9.
ldr x10, [sp, #24]
cbz x10, stock_name_format
find_recipe_han:
ldrb w11, [x10], #1
cbz w11, stock_name_format
cmp w11, #0xe3
b.lo find_recipe_han
cmp w11, #0xe9
b.hi find_recipe_han
cmp w11, #0xe3
b.ne localized_name_format
ldrb w11, [x10]
cmp w11, #0x90
b.lo find_recipe_han

localized_name_format:
ldrb w9, [x0]
tbnz w9, #0, long_name_format
add x0, x0, #1
b render_name_format
long_name_format:
ldr x0, [x0, #16]
render_name_format:
ldr x1, [sp, #24]
ldr x8, [sp, #32]
ldr x30, [sp, #8]
add sp, sp, #48
b #0x01308570 // cocos2d::StringUtils::format
stock_name_format:
ldp x1, x2, [sp, #16]
ldp x8, x9, [sp, #32]
ldp x0, x30, [sp], #48
cmp w9, #2
b.eq stock_text_name_format
b #0x0136aa70
stock_text_name_format:
b #0x0134b270

// The Chinese badge leaves its number slot between two groups of lettering.
navigation_rank_bonus_number:
adrp x9, #0x03977000
ldr x9, [x9, #0xb70]
ldr w9, [x9, #0x160]
cmp w9, #2
b.ne stock_rank_bonus_number
mov w9, #0x42780000 // 62 atlas units left of the English number.
fmov s5, w9
fsub s0, s0, s5
fmov s5, #0.625
fmul s4, s4, s5
stock_rank_bonus_number:
b #0x01347230
