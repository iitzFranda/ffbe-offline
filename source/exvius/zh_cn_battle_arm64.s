// BattleScriptMst::getLocalizedCommandParam has selected a locale field.
// Choose the side of the optional separator before the stock parser splits commands on '|'.
select_battle_dialogue:
sub sp, sp, #0x30
ldrb w9, [x20]
ldp x10, x11, [x20, #8]
lsr x2, x9, #1
add x0, x20, #1
tst w9, #1
csel x0, x11, x0, ne
csel x2, x10, x2, ne
stp x0, x2, [sp, #0x18]
adr x1, battle_language_separator
bl #0x0137e210
cbz x0, stock_battle_dialogue
ldp x1, x2, [sp, #0x18]
sub x10, x0, x1
// LocalizationManager singleton plus its current-language member.
adrp x9, #0x039b4000
ldr w9, [x9, #0x1d8]
cmp w9, #2
b.ne english_battle_dialogue
add x1, x0, #7
add x10, x10, #7
sub x2, x2, x10
b parse_battle_dialogue
english_battle_dialogue:
mov x2, x10
parse_battle_dialogue:
stp xzr, xzr, [sp]
str xzr, [sp, #0x10]
mov x0, sp
bl #0x01325f30
mov x8, x19
mov x0, sp
add x1, sp, #0x30
bl #0x01363a30
ldrb w8, [sp]
tbz w8, #0, battle_dialogue_done
ldr x0, [sp, #0x10]
bl #0x01328670
battle_dialogue_done:
add sp, sp, #0x30
b #0x01cde78c
stock_battle_dialogue:
add sp, sp, #0x30
mov x8, x19
mov x1, sp
mov x0, x20
b #0x01cde788
battle_language_separator:
.asciz "~ZH_CN~"
