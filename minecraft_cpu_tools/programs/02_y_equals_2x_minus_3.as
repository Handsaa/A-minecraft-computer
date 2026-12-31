; GRAPH 2: y = 2x - 3
;
; Standard unit scale with origin at screen (16,16). Visible integer-x samples are x=-6..9 (screen X=10..25), giving screen Y=1,3,...,31.
; Axes are one pixel thick and cross at (16,16).
; Coordinates are integer screen pixels; points outside 0..31 are omitted.
; Shared display setup: 32x32 pixels, one-pixel axes through (16,16).
; Screen coordinates: X=0..31, Y=0..31, with (0,0) bottom-left.
; I/O base R31=240; offsets 0=X, 1=Y, 2=draw, 5=commit, 6=clear buffer.
; LOD/STR offsets used here are all within the confirmed -16..+15 range.

LDI R31, 240
LDI R3, 1
STR R31, R0, 6       ; clear pixel buffer

; Horizontal axis: y=16, x=0..31
LDI R1, 0
LDI R2, 16
LDI R4, 32
.h_axis:
    STR R31, R1, 0
    STR R31, R2, 1
    STR R31, R0, 2
    ADI R1, 1, R1
    SUB R4, R3, R4
    BRH NOTZERO, .h_axis

; Vertical axis: x=16, y=0..31
LDI R1, 16
LDI R2, 0
LDI R4, 32
.v_axis:
    STR R31, R1, 0
    STR R31, R2, 1
    STR R31, R0, 2
    ADI R2, 1, R2
    SUB R4, R3, R4
    BRH NOTZERO, .v_axis


; Plot function points. Each point is written to the pixel buffer.
; The screen is committed once, after all points have been plotted.
LDI R1, 10
LDI R2, 1
STR R31, R1, 0
STR R31, R2, 1
STR R31, R0, 2
LDI R1, 11
LDI R2, 3
STR R31, R1, 0
STR R31, R2, 1
STR R31, R0, 2
LDI R1, 12
LDI R2, 5
STR R31, R1, 0
STR R31, R2, 1
STR R31, R0, 2
LDI R1, 13
LDI R2, 7
STR R31, R1, 0
STR R31, R2, 1
STR R31, R0, 2
LDI R1, 14
LDI R2, 9
STR R31, R1, 0
STR R31, R2, 1
STR R31, R0, 2
LDI R1, 15
LDI R2, 11
STR R31, R1, 0
STR R31, R2, 1
STR R31, R0, 2
LDI R1, 16
LDI R2, 13
STR R31, R1, 0
STR R31, R2, 1
STR R31, R0, 2
LDI R1, 17
LDI R2, 15
STR R31, R1, 0
STR R31, R2, 1
STR R31, R0, 2
LDI R1, 18
LDI R2, 17
STR R31, R1, 0
STR R31, R2, 1
STR R31, R0, 2
LDI R1, 19
LDI R2, 19
STR R31, R1, 0
STR R31, R2, 1
STR R31, R0, 2
LDI R1, 20
LDI R2, 21
STR R31, R1, 0
STR R31, R2, 1
STR R31, R0, 2
LDI R1, 21
LDI R2, 23
STR R31, R1, 0
STR R31, R2, 1
STR R31, R0, 2
LDI R1, 22
LDI R2, 25
STR R31, R1, 0
STR R31, R2, 1
STR R31, R0, 2
LDI R1, 23
LDI R2, 27
STR R31, R1, 0
STR R31, R2, 1
STR R31, R0, 2
LDI R1, 24
LDI R2, 29
STR R31, R1, 0
STR R31, R2, 1
STR R31, R0, 2
LDI R1, 25
LDI R2, 31
STR R31, R1, 0
STR R31, R2, 1
STR R31, R0, 2

STR R31, R0, 5       ; commit completed graph
HLT
