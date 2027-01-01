// Only change the selected display string after both native parsers have
// extracted the row ID. The English string, speaker IDs and script are intact.
// x0 = destination string, x1 = original input row. find_options_text checks
// the current language, catalog readiness, hash, length and every input byte.
localized_scene_row:
stp x0, x30, [sp, #-16]!
bl find_options_text
cbz x0, no_scene_row
ldrb w8, [x0]
ldp x10, x9, [x0, #8]
lsr x11, x8, #1
tst w8, #1
csinc x1, x9, x0, ne
csel x2, x11, x10, eq
ldp x0, x30, [sp], #16
b #0x01325f30
no_scene_row:
ldp x0, x30, [sp], #16
ret
