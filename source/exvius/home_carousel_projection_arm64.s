// Match carouselProjection in home_carousel.js for the released native client.
// d8 is the signed distance, d15 the screen centre, and d0 the stock X.
// Return d1 as the replaced fabs instruction did.
fabs d1, d8
fmov d2, #1.0
fcmp d1, d2
b.le carousel_projection_done
fsub d3, d1, d2
fmov d2, #4.0
adr x8, carousel_spacing_ratio
ldr d4, [x8]
fmadd d3, d3, d2, d4
fmul d3, d3, d15
fneg d2, d3
fcmp d8, #0.0
fcsel d3, d3, d2, ge
fadd d0, d15, d3
carousel_projection_done:
ret
.balign 8
carousel_spacing_ratio:
.quad 0x3ff1333333333333 // 344 / 320
