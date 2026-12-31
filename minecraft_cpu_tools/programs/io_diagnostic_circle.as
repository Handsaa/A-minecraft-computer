; IO_DIAGNOSTIC_CIRCLE.AS
; Draws a radius-4 circle centred at (16,16), displays "X=16 Y=16",
; and shows 4 on the number display.
;
; I/O base: R31 = 240
;   +0 X coordinate       (240)
;   +1 Y coordinate       (241)
;   +2 draw pixel         (242)
;   +5 commit pixel buf   (245)
;   +6 clear pixel buf    (246)
;   +7 write character    (247)
;   +8 commit char buf    (248)
;   +9 clear char buf     (249)
;   +10 show number       (250)
;
; Character codes:
;   X=16 Y=16 -> 19,18,2,7,0,20,18,2,7
;
; Circle points are generated using 8-way symmetry.
; For radius 4, midpoint-circle octant points are (0,4), (1,4), (2,3).
; Symmetric duplicates are omitted.

LDI R31, 240

; ------------------------------------------------------------
; Clear the pixel buffer.
; ------------------------------------------------------------
STR R31, R0, 6

; ------------------------------------------------------------
; Circle centred at (16,16), radius 4.
; The midpoint algorithm gives the following first-octant points:
; (0,4), (1,4), (2,3).
; Reflect each point across the 8 octants.
; ------------------------------------------------------------

; Octant point (0,4): unique symmetric positions
LDI R1, 16
LDI R2, 20
CALL plotpixel

LDI R1, 16
LDI R2, 12
CALL plotpixel

LDI R1, 20
LDI R2, 16
CALL plotpixel

LDI R1, 12
LDI R2, 16
CALL plotpixel

; Octant point (1,4): eight symmetric positions
LDI R1, 17
LDI R2, 20
CALL plotpixel

LDI R1, 15
LDI R2, 20
CALL plotpixel

LDI R1, 17
LDI R2, 12
CALL plotpixel

LDI R1, 15
LDI R2, 12
CALL plotpixel

LDI R1, 20
LDI R2, 17
CALL plotpixel

LDI R1, 12
LDI R2, 17
CALL plotpixel

LDI R1, 20
LDI R2, 15
CALL plotpixel

LDI R1, 12
LDI R2, 15
CALL plotpixel

; Octant point (2,3): eight symmetric positions
LDI R1, 18
LDI R2, 19
CALL plotpixel

LDI R1, 14
LDI R2, 19
CALL plotpixel

LDI R1, 18
LDI R2, 13
CALL plotpixel

LDI R1, 14
LDI R2, 13
CALL plotpixel

LDI R1, 19
LDI R2, 18
CALL plotpixel

LDI R1, 13
LDI R2, 18
CALL plotpixel

LDI R1, 19
LDI R2, 14
CALL plotpixel

LDI R1, 13
LDI R2, 14
CALL plotpixel

; Make the circle visible.
STR R31, R0, 5

; ------------------------------------------------------------
; Character display: "X=16 Y=16"
; Clear first, write all nine characters, then commit.
; ------------------------------------------------------------
STR R31, R0, 9

LDI R1, 19
STR R31, R1, 7       ; X
LDI R1, 18
STR R31, R1, 7       ; =
LDI R1, 2
STR R31, R1, 7       ; 1
LDI R1, 7
STR R31, R1, 7       ; 6
LDI R1, 0
STR R31, R1, 7       ; space
LDI R1, 20
STR R31, R1, 7       ; Y
LDI R1, 18
STR R31, R1, 7       ; =
LDI R1, 2
STR R31, R1, 7       ; 1
LDI R1, 7
STR R31, R1, 7       ; 6

STR R31, R0, 8       ; commit character buffer

; ------------------------------------------------------------
; Number display: show 4.
; ------------------------------------------------------------
LDI R1, 4
STR R31, R1, 10

HLT

; ------------------------------------------------------------
; Reusable pixel-writing subroutine.
; Input: R1 = X, R2 = Y
; ------------------------------------------------------------
plotpixel:
    STR R31, R1, 0
    STR R31, R2, 1
    STR R31, R0, 2
    RET
