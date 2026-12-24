// SpriteFrameCache normally returns a frame backed by an existing batch atlas.
// Upload a matched tile into that atlas so the frame, batch and button state
// remain valid for both initial rendering and later sprite changes.
localize_sort_frame:
ldrb w9, [x1]
tbz w9, #0, short_sort_frame_key
ldp x9, x10, [x1, #8]
b check_sort_frame_key
short_sort_frame_key:
lsr w9, w9, #1
add x10, x1, #1
check_sort_frame_key:
cmp x9, #5
b.lo stock_sort_frame
ldr w12, [x10]
movz w11, #0x6873 // "shop"
movk w11, #0x706f, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x7865 // "expt"
movk w11, #0x7470, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6145 // "Earl"
movk w11, #0x6c72, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6165 // "earl"
movk w11, #0x6c72, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6162 // "bann"
movk w11, #0x6e6e, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x616c // "labe"
movk w11, #0x6562, lsl #16
cmp w12, w11
b.eq search_ui_frames
and w13, w12, #0xffffff
movz w11, #0x6272 // "rb_"
movk w11, #0x005f, lsl #16
cmp w13, w11
b.eq search_ui_frames
movz w11, #0x6765 // "eg_"
movk w11, #0x005f, lsl #16
cmp w13, w11
b.eq search_ui_frames
movz w11, #0x6172 // "rare"
movk w11, #0x6572, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6573 // "sett"
movk w11, #0x7474, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6f73 // "sort"
movk w11, #0x7472, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x7665 // "even"
movk w11, #0x6e65, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x7365 // "esca"
movk w11, #0x6163, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x696d // "midd"
movk w11, #0x6464, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x696d // "mini"
movk w11, #0x696e, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x616d // "mail"
movk w11, #0x6c69, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6964 // "dic_"
movk w11, #0x5f63, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x696d // "miss"
movk w11, #0x7373, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6f68 // "home"
movk w11, #0x656d, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x7073 // "sp_d"
movk w11, #0x645f, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x7073 // "spd_"
movk w11, #0x5f64, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x7173 // "sq_l"
movk w11, #0x6c5f, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x7173 // "sq_n"
movk w11, #0x6e5f, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6568 // "help"
movk w11, #0x706c, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x7263 // "cre_"
movk w11, #0x5f65, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6361 // "achi"
movk w11, #0x6968, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6f6d // "mogm"
movk w11, #0x6d67, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x616c // "larg"
movk w11, #0x6772, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6170 // "part"
movk w11, #0x7472, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6f6e // "norm"
movk w11, #0x6d72, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x7261 // "aren"
movk w11, #0x6e65, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6172 // "raid"
movk w11, #0x6469, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6167 // "gach"
movk w11, #0x6863, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x7573 // "summ"
movk w11, #0x6d6d, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6f74 // "town"
movk w11, #0x6e77, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x656d // "menu"
movk w11, #0x756e, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6f77 // "worl"
movk w11, #0x6c72, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6968 // "hint"
movk w11, #0x746e, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6f6c // "load"
movk w11, #0x6461, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6874 // "then"
movk w11, #0x6e65, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6163 // "camp"
movk w11, #0x706d, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x796d // "mypa"
movk w11, #0x6170, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x7572 // "rule"
movk w11, #0x656c, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6566 // "fell"
movk w11, #0x6c6c, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6572 // "resu"
movk w11, #0x7573, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6572 // "remo"
movk w11, #0x6f6d, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6573 // "sear"
movk w11, #0x7261, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6172 // "rank"
movk w11, #0x6b6e, lsl #16
cmp w12, w11
b.eq search_ui_frames
cmp x9, #8
b.lo stock_sort_frame
movz w11, #0x6f63 // "comm"
movk w11, #0x6d6d, lsl #16
cmp w12, w11
b.ne check_unit_quest_key
ldr w12, [x10, #4]
movz w11, #0x6e6f // "onR_"
movk w11, #0x5f52, lsl #16
cmp w12, w11
b.eq search_ui_frames
and w13, w12, #0xffffff
movz w11, #0x6e6f // "on_" in common_label and common_btn
movk w11, #0x005f, lsl #16
cmp w13, w11
b.eq search_ui_frames
b stock_sort_frame
check_unit_quest_key:
movz w11, #0x7571 // "ques"
movk w11, #0x7365, lsl #16
cmp w12, w11
b.eq check_quest_frame_key
movz w11, #0x6162 // "batt"
movk w11, #0x7474, lsl #16
cmp w12, w11
b.eq check_battle_frame_key
movz w11, #0x6e75 // "unit"
movk w11, #0x7469, lsl #16
cmp w12, w11
b.ne stock_sort_frame
ldr w12, [x10, #4]
movz w11, #0x625f // "_bs_"
movk w11, #0x5f73, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6c5f // "_lab"
movk w11, #0x6261, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6c5f // "_lea"
movk w11, #0x6165, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6c5f // "_lat"
movk w11, #0x7461, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x695f // "_ite"
movk w11, #0x6574, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x725f // "_rat"
movk w11, #0x7461, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x725f // "_rar"
movk w11, #0x7261, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x775f // "_wav"
movk w11, #0x7661, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6c5f // "_lvu"
movk w11, #0x7576, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x635f // "_cha"
movk w11, #0x6168, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x735f // "_ski"
movk w11, #0x696b, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6d5f // "_mag"
movk w11, #0x6761, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x735f // "_spe"
movk w11, #0x6570, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6e5f // "_not"
movk w11, #0x746f, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x625f // "_btn"
movk w11, #0x6e74, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x745f // "_tab"
movk w11, #0x6261, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x655f // "_equ"
movk w11, #0x7571, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x725f // "_res"
movk w11, #0x7365, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x735f // "_sta"
movk w11, #0x6174, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x6d5f // "_mul"
movk w11, #0x6c75, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x705f // "_par"
movk w11, #0x7261, lsl #16
cmp w12, w11
b.ne stock_sort_frame
b search_ui_frames

check_quest_frame_key:
ldr w12, [x10, #4]
movz w11, #0x5f74 // "t_ra"
movk w11, #0x6172, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x5f74 // "t_cl"
movk w11, #0x6c63, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x5f74 // "t_un"
movk w11, #0x6e75, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x5f74 // "t_ta"
movk w11, #0x6174, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x5f74 // "t_mi"
movk w11, #0x696d, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x5f74 // "t_le"
movk w11, #0x656c, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x5f74 // "t_wa"
movk w11, #0x6177, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x5f74 // "t_no"
movk w11, #0x6f6e, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x5f74 // "t_ne"
movk w11, #0x656e, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x5f74 // "t_st"
movk w11, #0x7473, lsl #16
cmp w12, w11
b.ne stock_sort_frame
b search_ui_frames

check_battle_frame_key:
ldr w12, [x10, #4]
movz w11, #0x656c // "le_a"
movk w11, #0x615f, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x656c // "le_t"
movk w11, #0x745f, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x656c // "le_c"
movk w11, #0x635f, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x656c // "le_l"
movk w11, #0x6c5f, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x656c // "le_u"
movk w11, #0x755f, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x656c // "le_p"
movk w11, #0x705f, lsl #16
cmp w12, w11
b.eq search_ui_frames
movz w11, #0x656c // "lenu"
movk w11, #0x756e, lsl #16
cmp w12, w11
b.ne stock_sort_frame

search_ui_frames:
stp x29, x30, [sp, #-80]!
mov x29, sp
stp x19, x20, [sp, #16]
stp x21, x22, [sp, #32]
stp x23, x24, [sp, #48]
str x25, [sp, #64]
mov x20, x10
bl stock_sort_frame
mov x19, x0
cbz x19, return_sort_frame
mov x24, xzr
read_ui_tile_catalog:
adrp x21, #@SORT_SPRITE_PAGE@
add x21, x21, #@SORT_SPRITE_OFFSET@
ldr w23, [x21]
add x22, x21, #8
find_sort_tile:
ldr w1, [x22, #20]
add x1, x21, x1
mov x0, x20
bl #0x0130e4b0 // strcmp
cbz w0, matched_sort_tile
add x22, x22, #48
subs w23, w23, #1
b.ne find_sort_tile
b return_sort_frame

matched_sort_tile:
adrp x9, #0x03977000
ldr x9, [x9, #0xb70]
ldr w9, [x9, #0x160]
cmp w9, #2
cset w23, eq
cbnz w23, validate_sort_frame
ldr w8, [x22, #32]
cbz w8, return_sort_frame // No Chinese pixels to restore.
validate_sort_frame:
cbnz x24, validate_ui_texture
ldrb w8, [x19, #0x58] // SpriteFrame::_rotated
cbnz w8, return_sort_frame
ldp x8, x9, [x19, #0x48] // SpriteFrame::_rectInPixels
ldp x10, x11, [x22]
cmp x8, x10
ccmp x9, x11, #0, eq
b.ne return_sort_frame
mov x0, x19
bl #0x02a8b2a0 // SpriteFrame::getTexture()
cbz x0, return_sort_frame
mov x24, x0
validate_ui_texture:
ldr w8, [x24, #0x24] // Texture2D pixel format
cmp w8, #2 // RGBA8888
b.ne return_sort_frame
ldrb w8, [x24, #0x44] // Texture2D premultiplied alpha flag
cbz w8, return_sort_frame
ldp w8, w9, [x24, #0x28] // Texture2D pixel dimensions
ldrh w10, [x22, #16]
ldrh w11, [x22, #18]
cmp w8, w10
ccmp w9, w11, #0, eq
b.ne return_sort_frame
ldr w25, [x24, #0x30] // GL texture name
ldp w8, w9, [x22, #32]
ldr x10, [x22, #40]
cmp w8, w23
ccmp w9, w25, #0, eq
ccmp x10, x24, #0, eq
b.eq return_sort_frame
cbnz w23, upload_sort_tile
// On returning to English, leave a newly loaded stock atlas alone.
cmp w9, w25
ccmp x10, x24, #0, eq
b.ne return_sort_frame
upload_sort_tile:
// The atlas loader can leave eight-byte unpack alignment. These RGBA tiles
// are tightly packed, including odd-width frames such as the battle reload.
mov w0, #0x0cf5 // GL_UNPACK_ALIGNMENT
add x1, sp, #72
bl #0x01330f10 // glGetIntegerv
mov w0, #0x0cf5
mov w1, #4
bl #0x01338110 // glPixelStorei
ldp w8, w9, [x22, #24]
cmp w23, #0
csel w8, w9, w8, ne
add x1, x21, x8
ldp s0, s1, [x22]
ldp s2, s3, [x22, #8]
fcvtzs w2, s0
fcvtzs w3, s1
fcvtzs w4, s2
fcvtzs w5, s3
mov x0, x24
bl #0x02b1753c // Texture2D::updateWithData
mov w20, w0
mov w0, #0x0cf5
ldr w1, [sp, #72]
bl #0x01338110 // glPixelStorei
cbz w20, return_sort_frame
stp w23, w25, [x22, #32]
str x24, [x22, #40]
return_sort_frame:
mov x0, x19
ldp x19, x20, [sp, #16]
ldp x21, x22, [sp, #32]
ldp x23, x24, [sp, #48]
ldr x25, [sp, #64]
ldp x29, x30, [sp], #80
ret

stock_sort_frame:
sub sp, sp, #0x70
b #0x02a8f074

// SpriteStudio loads its atlases without going through SpriteFrameCache.
localize_animation_texture:
mov w8, wzr
b localize_named_texture

// Summon buttons and tutorial pages are individual PNGs. Match their basename
// in the catalogue and update the native texture without changing its geometry.
localize_catalog_texture:
mov w8, #1
b localize_named_texture

// The standalone r54 Home artwork and local menu images are files, loaded
// by TextureCache. Handle both a fresh image and a cached language switch.
shop_disk_texture:
mov w8, #2
b localize_named_texture
shop_cached_texture:
mov w8, #3
b localize_named_texture
shop_banner_sprite:
mov w8, #4
localize_named_texture:
stp x29, x30, [sp, #-80]!
mov x29, sp
stp x19, x20, [sp, #16]
stp x21, x22, [sp, #32]
stp x23, x24, [sp, #48]
str x25, [sp, #64]
mov w25, w8
mov x20, x1
cmp w25, #4
b.eq shop_banner_read
cmp w25, #2
b.eq shop_disk_read
b.hi shop_cache_read
bl #0x01f39248
b texture_loaded
shop_disk_read:
bl #0x0137d200
b texture_loaded
shop_cache_read:
bl #0x0130fd10
b texture_loaded
shop_banner_read:
mov x21, x0
bl #0x01384ec0 // Sprite::initWithFile - returns bool, unlike the texture calls.
mov x19, x0
tbz w19, #0, return_sort_frame
mov x0, x21
bl #0x02a85c6c // Sprite::getTexture
cbz x0, return_sort_frame
mov x24, x0
b texture_key_from_path
texture_loaded:
mov x19, x0
cbz x19, return_sort_frame
mov x24, x0
texture_key_from_path:
ldrb w9, [x20]
ldp x10, x11, [x20, #8]
lsr x12, x9, #1
tst w9, #1
add x0, x20, #1
csel x0, x11, x0, ne
csel x9, x10, x12, ne
add x20, x0, x9
texture_basename_scan:
cmp x20, x0
b.eq match_texture_basename
ldurb w10, [x20, #-1]
cmp w10, #47
b.eq match_texture_basename
sub x20, x20, #1
b texture_basename_scan
match_texture_basename:
cbnz w25, use_texture_key
mov x0, x20
adr x1, vortex_texture_basename
bl #0x0130e4b0 // strcmp
cbz w0, use_vortex_title_key
mov x0, x20
adr x1, result_texture_basename
bl #0x0130e4b0 // strcmp
cbz w0, use_texture_key
mov x0, x20
adr x1, battle_texture_basename
bl #0x0130e4b0 // strcmp
cbz w0, use_texture_key
mov x0, x20
adr x1, battle_ext2_texture_basename
bl #0x0130e4b0 // strcmp
cbz w0, use_texture_key
mov x0, x20
adr x1, battle_chain_texture_basename
bl #0x0130e4b0 // strcmp
cbz w0, use_texture_key
mov x0, x20
adr x1, title_texture_basename
bl #0x0130e4b0 // strcmp
cbz w0, use_texture_key
mov x0, x20
adr x1, common_texture_basename
bl #0x0130e4b0 // strcmp
cbz w0, use_texture_key
mov x0, x20
adr x1, mission_texture_basename
bl #0x0130e4b0 // strcmp
cbz w0, use_texture_key
mov x0, x20
adr x1, arena_texture_basename
bl #0x0130e4b0 // strcmp
cbz w0, use_texture_key
mov x0, x20
adr x1, equipment_enhancement_texture_basename
bl #0x0130e4b0 // strcmp
cbz w0, use_texture_key
mov x0, x20
adr x1, quest_texture_basename
bl #0x0130e4b0 // strcmp
cbnz w0, return_sort_frame
b use_texture_key
use_vortex_title_key:
adr x20, vortex_title_key
use_texture_key:
b read_ui_tile_catalog

// GachaDetailMst::getUseCostValue returns 1 for absent cost entries.
// Skip the detail-screen price when the free step-up button already labels it.
skip_free_summon_price:
add x8, sp, #0x50
bl compare_free_summon_button
b.ne compare_summon_price
b #0x0214439c // Continue with the panel and button setup.
compare_summon_price:
cmp w23, #1
b #0x02144298

// No cost item is attached to a free step. Bypass the possession label and
// use zero row height. The normal cleanup and remaining-limit layout follow.
skip_free_summon_possession:
cbz x0, check_free_summon_possession
b #0x021350c0
check_free_summon_possession:
ldr x8, [x19, #0x640]
add x8, x8, #0xa8
bl compare_free_summon_button
b.ne show_summon_possession
fmov s8, wzr
b #0x02133a10
show_summon_possession:
b #0x021337f4

compare_free_summon_button:
ldrb w9, [x8]
cmp w9, #32 // 16-byte libc++ short string
b.ne free_summon_compare_done
ldur x10, [x8, #1]
ldur x11, [x8, #9]
adr x8, free_summon_button_base
ldp x8, x9, [x8]
cmp x8, x10
ccmp x9, x11, #0, eq
free_summon_compare_done:
ret

.p2align 3
free_summon_button_base:
.ascii "gacha_btn_r_free"
