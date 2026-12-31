; GRAPH 1: y = x
; Draws the requested diagonal pixels (0,0), (1,1), ... (31,31).
; The diagonal passes through the centered axes intersection (16,16).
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

LDI R1, 0
LDI R4, 32
.diagonal:
    STR R31, R1, 0
    STR R31, R1, 1
    STR R31, R0, 2
    ADI R1, 1, R1
    SUB R4, R3, R4
    BRH NOTZERO, .diagonal

STR R31, R0, 5
HLT
