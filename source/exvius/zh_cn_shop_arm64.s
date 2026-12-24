// r54 formats a temporary display string for each dropdown row. At this
// call site x28-16 is the original name and x28+8 is the live decimal count.
// Only rewrite the temporary in x2. Do not modify the filter data or row id.
shop_archive_caption:
sub sp, sp, #128
stp x0, x1, [sp]
stp x2, x3, [sp, #16]
stp x4, x30, [sp, #32]
stp d0, d1, [sp, #48]
sub x1, x28, #16
bl find_options_text
cbz x0, shop_archive_draw
mov x1, x0
add x8, x28, #8
ldrb w9, [x8]
ldp x10, x11, [x8, #8]
tst w9, #1
csinc x11, x11, x8, ne
lsr w9, w9, #1
csel x10, x10, x9, ne
sub x9, x10, #1
cmp x9, #9
b.hi shop_archive_draw
// A space, full-width parentheses and up to ten full-width digits.
mov w9, #0xef20
movk w9, #0x88bc, lsl #16
str w9, [sp, #64]
add x12, sp, #68
mov w13, #0xbcef
shop_archive_digit:
ldrb w9, [x11], #1
sub w9, w9, #48
cmp w9, #9
b.hi shop_archive_draw
add w9, w9, #0x90
strh w13, [x12], #2
strb w9, [x12], #1
subs x10, x10, #1
b.ne shop_archive_digit
strh w13, [x12], #2
mov w9, #0x89
strb w9, [x12], #1
add x9, sp, #64
sub x12, x12, x9
str x12, [sp, #112]
ldr x0, [sp, #16]
bl #0x02d5d330 // string::operator=(const string&)
add x1, sp, #64
ldr x2, [sp, #112]
bl #0x0190268c // string::append(const char*, size_t)
shop_archive_draw:
ldp x0, x1, [sp]
ldp x2, x3, [sp, #16]
ldp x4, x30, [sp, #32]
ldp d0, d1, [sp, #48]
add sp, sp, #128
b #0x04218f50

// Only localize the temporary heading. r54 constructs the unselected "All"
// value inline instead of going through the archive label helper.
shop_filter_title:
sub sp, sp, #48
stp x0, x30, [sp]
stp x1, x2, [sp, #16]
add x1, sp, #112 // Original sp + 0x40, the separate option string.
bl find_options_text
cbz x0, shop_prefix
ldrb w8, [x0]
ldp x9, x10, [x0, #8]
tst w8, #1
csinc x1, x10, x0, ne
lsr w8, w8, #1
csel x2, x9, x8, ne
stp x1, x2, [sp, #16]
shop_prefix:
ldr x1, [sp]
bl find_options_text
cbz x0, shop_prefix_done
mov x1, x0
ldr x0, [sp]
bl #0x02d5d330
shop_prefix_done:
ldp x0, x30, [sp]
ldp x1, x2, [sp, #16]
add sp, sp, #48
b #0x01380970

// The offline step panel copies the current label through a UTF-8 constructor.
// x0 is the destination and x8 points to the original std::string at this site.
shop_step_caption:
stp x0, x30, [sp, #-32]!
str x1, [sp, #16]
mov x1, x8
bl find_options_text
ldr x1, [sp, #16]
cbz x0, shop_step_original
ldrb w9, [x0]
ldr x10, [x0, #16]
tst w9, #1
csinc x1, x10, x0, ne
ldp x0, x30, [sp], #32
// On a translated label, continue at the panel's own createWithSystemFont
// fallback (0x421b400) instead of NotoSerif, which has no Chinese glyphs.
// Keep the same text constructor, dimensions, colour and touch target.
add x30, x30, #0x164
b #0x03f1b5dc
shop_step_original:
ldp x0, x30, [sp], #32
b #0x03f1b5dc

// Keep the offline exchange link's original button and destination. The
// native label helper reads its const string from x2, with the width intact.
shop_link_caption:
stp x0, x30, [sp, #-32]!
str x1, [sp, #16]
mov x1, x2
bl find_options_text
cmp x0, #0
csel x2, x0, x2, ne
ldr x1, [sp, #16]
ldp x0, x30, [sp], #32
b #0x01e7b8a4

// Offline products look up a string by decimal product id. Keep the native
// result (including an empty result) on a miss, and only replace nonempty
// display strings. The product, reward, price and transaction never change.
shop_product_name:
adr x9, shop_name_prefix
mov w10, #24
b shop_product_lookup
shop_product_description:
adr x9, shop_desc_prefix
mov w10, #28
shop_product_lookup:
sub sp, sp, #112
stp x0, x30, [sp]
stp x8, x9, [sp, #16]
str x10, [sp, #32]
bl #0x041ee64c
str x0, [sp, #40]
ldp x8, x9, [sp, #16]
ldrb w10, [x8]
cbz w10, shop_product_done
ldr x10, [sp, #32]
ldr x11, [sp]
ldrb w12, [x11]
cmp w12, #18 // The nine-character short string from the product number.
b.ne shop_product_done
ldrb w12, [x11, #1]
cmp w12, #57 // Only offline products starting with 9.
b.ne shop_product_done
// Read-only long string view for find_options_text. No C++ object takes
// ownership of the scratch buffer at sp+72. Prefix and ID fit in 37 bytes.
add x12, sp, #72
ldp x13, x14, [x9]
ldp x15, x16, [x9, #16]
stp x13, x14, [x12]
stp x15, x16, [x12, #16]
add x13, x12, x10
ldur x14, [x11, #1]
ldrb w15, [x11, #9]
str x14, [x13]
strb w15, [x13, #8]
strb wzr, [x13, #9]
mov w9, #41
str x9, [sp, #48]
add x10, x10, #9
stp x10, x12, [sp, #56]
add x1, sp, #48
bl find_options_text
cbz x0, shop_product_done
mov x1, x0
ldr x0, [sp, #16]
bl #0x02d5d330
shop_product_done:
ldr x0, [sp, #40]
ldr x30, [sp, #8]
add sp, sp, #112
ret
.p2align 3
shop_name_prefix:
.ascii "MST_NVSHOP_PRODUCT_NAME_"
.quad 0
shop_desc_prefix:
.ascii "MST_NVSHOP_PRODUCT_LONG_DES_"
.word 0

// The compact offline header is copied from a temporary string at fp-40.
shop_header:
stp x0, x30, [sp, #-32]!
str x1, [sp, #16]
sub x1, x29, #40
bl find_options_text
cbz x0, shop_original_header
mov x1, x0
ldp x0, x30, [sp], #32
b #0x02d5d330
shop_original_header:
ldr x1, [sp, #16]
ldp x0, x30, [sp], #32
b #0x01325f30

// Only translate the title and body passed to the stock confirmation dialog.
shop_stock_prompt:
stp x0, x30, [sp, #-32]!
str x1, [sp, #16]
mov x1, x2
bl find_options_text
cmp x0, #0
csel x2, x0, x2, ne
mov x1, x3
bl find_options_text
cmp x0, #0
csel x3, x0, x3, ne
ldr x1, [sp, #16]
ldp x0, x30, [sp], #32
b #0x01345ae0
