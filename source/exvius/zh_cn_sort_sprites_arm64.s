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
// The table is sorted by ASCII basename. A binary search plus exact
// frame/atlas validation replaces the growing hand-coded prefix list.
cmp x9, #5
b.lo stock_sort_frame
add x11, x10, x9
ldur w12, [x11, #-4]
movz w11, #0x702e // ".png"
movk w11, #0x676e, lsl #16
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
mov w25, wzr
find_sort_tile:
cmp w25, w23
b.hs return_sort_frame
add w8, w23, w25
lsr w8, w8, #1
mov w9, #48
madd x22, x8, x9, x21
add x22, x22, #8
ldr w1, [x22, #20]
add x1, x21, x1
mov x0, x20
bl #0x0130e4b0 // strcmp
cbz w0, matched_sort_tile
add w8, w23, w25
lsr w8, w8, #1
cmp w0, #0
csel w23, w8, w23, lt
csinc w25, w25, w8, lt
b find_sort_tile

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
// Keep the original raw format for older bundles. For r54's extended set,
// inflate a single validated image only on a texture or language change.
ldp w8, w9, [x22, #24]
cmp w23, #0
csel w8, w9, w8, ne
add x20, x21, x8
ldr w21, [x21, #4]
cbnz w21, inflate_ui_tile
ldrb w8, [x24, #0x44]
cbz w8, return_sort_frame
b upload_raw_tile
inflate_ui_tile:
ldp w9, w10, [x20]
ldp s0, s1, [x22, #8]
fcvtzu w11, s0
fcvtzu w12, s1
mul w11, w11, w12
lsl w11, w11, #2
cmp w10, w11
b.ne return_sort_frame
cbz w10, return_sort_frame
mov w9, #0x1000000
cmp w10, w9
b.hi return_sort_frame
str x10, [sp, #72]
mov w0, w10
bl #0x0135dda0 // malloc
cbz x0, return_sort_frame
ldr w3, [x20]
add x2, x20, #8
add x1, sp, #72
mov x20, x0
bl #0x0137a560 // uncompress
cbnz w0, free_failed_tile
ldr x9, [sp, #72]
ldp s0, s1, [x22, #8]
fcvtzu w10, s0
fcvtzu w11, s1
mul w10, w10, w11
lsl w10, w10, #2
cmp x9, x10
b.ne free_failed_tile
// Some offline category banners start as RGB PNGs. Cocos loads them as
// non-premultiplied RGBA. Premultiplied pixels are interchangeable here
// only if every alpha byte is fully opaque.
ldrb w8, [x24, #0x44]
cbnz w8, upload_raw_tile
add x11, x20, #3
check_opaque_ui_tile:
ldrb w8, [x11], #4
cmp w8, #255
b.ne free_failed_tile
subs x9, x9, #4
b.ne check_opaque_ui_tile
upload_raw_tile:
// The atlas loader can leave eight-byte unpack alignment. These RGBA tiles
// are tightly packed, including odd-width frames such as the battle reload.
mov w0, #0x0cf5 // GL_UNPACK_ALIGNMENT
add x1, sp, #72
bl #0x01330f10 // glGetIntegerv
mov w0, #0x0cf5
mov w1, #4
bl #0x01338110 // glPixelStorei
mov x1, x20
ldp s0, s1, [x22]
ldp s2, s3, [x22, #8]
fcvtzs w2, s0
fcvtzs w3, s1
fcvtzs w4, s2
fcvtzs w5, s3
mov x0, x24
bl #0x02b1753c // Texture2D::updateWithData
str w0, [sp, #76]
mov w0, #0x0cf5
ldr w1, [sp, #72]
bl #0x01338110 // glPixelStorei
cbz w21, check_upload_result
mov x0, x20
bl #0x01319830 // free
check_upload_result:
ldr w8, [sp, #76]
cbz w8, return_sort_frame
stp w23, w25, [x22, #32]
str x24, [x22, #40]
b return_sort_frame
free_failed_tile:
mov x0, x20
bl #0x01319830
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
vortex_cpk_texture:
mov w8, #5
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
cmp w25, #5
b.eq vortex_cpk_read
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
// r54 checks CPKs before materializing a local menu image. Retain the
// original Texture2D and its cache ownership on both the hit and miss paths.
vortex_cpk_read:
bl #0x01ef2154
mov x19, x0
cbz x19, return_sort_frame
cbz x20, return_sort_frame
mov x24, x19
mov x0, x20
mov w1, #47
bl #0x01384260 // strrchr(path, '/')
cbz x0, vortex_cpk_basename
add x20, x0, #1
vortex_cpk_basename:
mov x0, x20
adr x1, vortex_spd_prefix
mov w2, #4
bl #0x01367210 // strncmp
cbz w0, read_ui_tile_catalog
mov x0, x20
adr x1, vortex_area_prefix
mov w2, #6
bl #0x01367210
cbz w0, read_ui_tile_catalog
mov x0, x20
adr x1, vortex_global_prefix
mov w2, #11
bl #0x01367210
cbz w0, read_ui_tile_catalog
b return_sort_frame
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
vortex_spd_prefix:
.asciz "spd_"
vortex_area_prefix:
.asciz "event_"
vortex_global_prefix:
.asciz "global_spd_"
.balign 4
