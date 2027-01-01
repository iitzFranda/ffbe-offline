// These entries are called from the v0.1.93 instructions checked by the builder.
b register_simplified_chinese
b select_resources
b draw_language_button
b confirmation_language_name
b draw_current_language
b story_text_fallback
b teller_name_column_patch
@BATTLE_ENTRY@
@NPC_NAME_ENTRY@
@MST_TEXT_ENTRY@
@UNIT_UI_ENTRY@
@SORT_SPRITE_ENTRY@
@ANIMATION_TEXTURE_ENTRY@
@NAMED_TEXTURE_ENTRY@
@SUMMON_FREE_PRICE_ENTRY@
@SUMMON_FREE_POSSESSION_ENTRY@
@OPTIONS_ENTRIES@

// At the end of LocalizationEnum's constructor, reuse its temporary LangSchema.
// Read the existing English enum value and copy its schema for the preview's fallback.
register_simplified_chinese:
stp x29, x30, [sp, #-48]!
mov x29, sp
stp x19, x20, [sp, #16]
mov x20, x19
mov x19, x0
ldr x8, [x20, #0x10]
ldr w10, [x20, #0x24]
find_english:
cbz x8, finish_registration
ldr w9, [x8, #0x20]
cmp w9, w10
b.eq copy_english
b.gt look_left
ldr x8, [x8, #8]
b find_english
look_left:
ldr x8, [x8]
b find_english
copy_english:
mov x0, x19
add x1, x8, #0x28
bl #0x013235a0
add x0, x19, #8
adr x1, preference_name
mov x2, #27
bl #0x01325f30
add x0, x19, #0x20
adr x1, language_code
mov x2, #5
bl #0x01325f30
// LangSchema refers to its enum value by pointer. The singleton owns this value
// for the process lifetime, just like its built-in language members.
mov w0, #4
bl #0x013261d0
str x0, [x19]
mov x1, x0
mov x0, x20
mov x2, x19
bl #0x01a615d0
@OPTIONS_INITIALIZE@
finish_registration:
mov x0, x19
ldp x19, x20, [sp, #16]
ldp x29, x30, [sp], #48
b #0x01344ae0

// Keep the saved name and enum distinct. Use English resource paths for v0.1.93's
// preview so that both choices can run against the existing downloaded data.
// When a story column is requested, point this language's map/event text at the
// appended column while leaving the UI resource suffix on English.
select_resources:
cmp w20, #2
b.ne native_schema_assignment
stp x0, x30, [sp, #-16]!
bl #0x013235a0
ldr x0, [sp]
add x0, x0, #0x20
adr x1, english_code
mov x2, #2
bl #0x01325f30
@STORY_COLUMN@
ldp x0, x30, [sp], #16
ret
native_schema_assignment:
b #0x013235a0

// The parser has already extracted the row ID, English text and selected text.
// If the selected story column is missing (an unpatched pack), reuse the English
// text so the scene falls back to the source language instead of showing the key.
story_text_fallback:
@SCENE_TEXT@
cbnz x9, story_text_fallback_done
ldrb w8, [sp, #0x38]
ldp x10, x9, [sp, #0x40]
tst w8, #1
lsr x11, x8, #1
add x1, sp, #0x39
csel x1, x9, x1, ne
csel x2, x11, x10, eq
add x0, sp, #0x20
bl #0x01325f30
ldrb w8, [sp, #0x20]
ldr x9, [sp, #0x28]
lsr x10, x8, #1
tst w8, #1
csel x9, x10, x9, eq
story_text_fallback_done:
b #0x01a34fa0

// The teller loader uses the story column. Older packs can omit the appended field.
teller_name_column_patch:
cbz w1, parse_teller_name
sub sp, sp, #0x20
stp x0, x2, [sp]
stp x3, x30, [sp, #0x10]
bl #0x01a36cd0
@SCENE_TELLER@
ldr x3, [sp, #0x10]
ldrb w8, [x3]
ldr x9, [x3, #8]
lsr x10, x8, #1
tst w8, #1
csel x8, x10, x9, eq
ldr x30, [sp, #0x18]
cbnz x8, teller_name_parsed
ldp x0, x2, [sp]
mov w1, wzr
add sp, sp, #0x20
parse_teller_name:
b #0x01a36cd0
teller_name_parsed:
add sp, sp, #0x20
ret

// Use the native button background and touch handler. Draw the new label in the
// same scene layer because the stock sprite atlas has no Simplified Chinese tile.
draw_language_button:
cmp w2, #102
b.ne native_language_button
sub sp, sp, #80
stp x29, x30, [sp, #64]
add x29, sp, #64
stp x19, x0, [sp, #40]
str x4, [sp, #56]
fcvtzs w9, s0
fcvtzs w10, s1
stp w9, w10, [sp, #24]
str w1, [sp, #32]
mov x4, xzr
mov x6, xzr
bl #0x0130af10
mov x19, x0
// The original caption was created before the button. Hide the unused sprite.
ldr x0, [sp, #56]
cbz x0, draw_simplified_label
mov w1, wzr
bl #0x0133bd50
draw_simplified_label:
mov x0, sp
adr x1, simplified_label
bl #0x01334aa0
ldr x0, [sp, #48]
ldr w1, [sp, #32]
mov x2, sp
ldp w3, w4, [sp, #24]
mov w5, w20
mov w6, w23
bl #0x01377f10
mov x0, x19
ldr x19, [sp, #40]
ldp x29, x30, [sp, #64]
add sp, sp, #80
ret
native_language_button:
b #0x0130af10

confirmation_language_name:
cmp w1, #2
b.ne native_confirmation_name
mov x0, x8
adr x1, simplified_label
b #0x01334aa0
native_confirmation_name:
sub sp, sp, #0x1b0
b #0x023226a0

// Options paints the currently selected language in a separate caption. For the
// preview locale, use that caption's bounds and the Options content layer.
draw_current_language:
adrp x9, #0x03977000
ldr x9, [x9, #0xb70]
ldr w9, [x9, #0x160]
cmp w9, #2
b.ne native_caption_position
ldr w10, [sp, #0x8c]
sub sp, sp, #80
stp x29, x30, [sp, #64]
add x29, sp, #64
stp x19, x20, [sp, #48]
mov x19, x0
fcvtzs w9, s0
fcvtzs w11, s1
stp w9, w11, [sp, #24]
str w10, [sp, #32]
blr x8
mov x0, x19
mov w1, wzr
bl #0x0133bd50
mov x0, x19
bl #0x013391b0
mov w20, w0
mov x0, x19
bl #0x01358900
str w0, [sp, #36]
mov x0, sp
adr x1, simplified_label
bl #0x01334aa0
mov x0, xzr
ldr w1, [sp, #32]
mov x2, sp
ldp w3, w4, [sp, #24]
mov w5, w20
ldr w6, [sp, #36]
bl #0x01377f10
ldp x19, x20, [sp, #48]
ldp x29, x30, [sp, #64]
add sp, sp, #80
ret
native_caption_position:
br x8

@OPTIONS_CODE@
@SORT_SPRITE_CODE@
@BATTLE_CODE@
vortex_texture_basename:
.asciz "home_animation.png"
vortex_title_key:
.asciz "res_spd_title.png"
result_texture_basename:
.asciz "quest_result_animation.png"
battle_texture_basename:
.asciz "battle_animation.png"
battle_ext2_texture_basename:
.asciz "battle_animation_ext2.png"
battle_chain_texture_basename:
.asciz "battle_chain_animation.png"
title_texture_basename:
.asciz "title_animation.png"
common_texture_basename:
.asciz "common_animation.png"
mission_texture_basename:
.asciz "mission_animation.png"
quest_texture_basename:
.asciz "quest_animation.png"
arena_texture_basename:
.asciz "rankingbattle_animation.png"
equipment_enhancement_texture_basename:
.asciz "equipgrow_animation.png"
preference_name:
.asciz "LANGUAGE_SIMPLIFIED_CHINESE"
language_code:
.asciz "zh-CN"
english_code:
.asciz "en"
simplified_label:
@SIMPLIFIED_LABEL@
@OPTIONS_DATA@
