b quest_detail_url
b quest_detail_from_webview

// The WebView calls through its secondary base table. getUrl returns a libc++
// string via x8. The scene already stores cid as a decimal string at +0x690.
quest_detail_from_webview:
sub x0, x0, #0x5e0
quest_detail_url:
stp x19, x20, [sp, #-32]!
str x30, [sp, #16]
add x20, x0, #0x690
mov x19, x8
bl quest_detail_original
mov x0, x19
adr x1, quest_detail_query
mov x2, #5
bl #0x01380970
ldrb w9, [x20]
ldp x10, x11, [x20, #8]
lsr w12, w9, #1
tst w9, #1
add x1, x20, #1
csel x1, x11, x1, ne
csel x2, x10, x12, ne
mov x0, x19
bl #0x01380970
adrp x9, #0x03977000
ldr x9, [x9, #0xb70]
ldr w9, [x9, #0x160]
cmp w9, #2
b.ne quest_detail_return
mov x0, x19
adr x1, quest_detail_chinese
mov x2, #5
bl #0x01380970
quest_detail_return:
ldr x30, [sp, #16]
ldp x19, x20, [sp], #32
ret
quest_detail_original:
sub sp, sp, #0x50
b #0x02554030
quest_detail_query:
.asciz "?cid="
quest_detail_chinese:
.asciz "&zh=1"
.balign 4
