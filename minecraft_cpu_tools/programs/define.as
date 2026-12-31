LDI R28, 0
LDI R29, 10
LDI R30, 255
LDI R31, 239
LDI R2, 192

.input
    STR R31, R2
    LOD R30, R1
    SUB R1, R0, R3
    BRH ZERO .empty
    STR R28, R1
    ADI R28, 1

.empty
    ADI R29, 255
    SUB R29, R0, R3
    BRH NOTZERO .input

; PARSING
LDI R1, 3
LDI R2, 15
LDI R4, 60
LDI R5, 12
LDI R30, 19
LDI R29, 1

; Find caret

LOD R1, R3
SUB R3, R2, R0
BRH NOTZERO .check4

; Caret at address 3: implicit positive a

LDI R8, 3
STR R4, R29
JMP .checkX

; Check for caret at address 4

.check4
    LOD R1, R3, 1
    SUB R3, R2, R0
    BRH NOTZERO .check5

    LDI R8, 4
    LOD R1, R6, -1
    SUB R6, R5, R0
    BRH NOTZERO .a

    ; Implicit negative a = -1
    LDI R7, 255
    STR R4, R7
    JMP .checkX

.a
    ; Explicit positive a
    ADI R6, 255
    STR R4, R6
    JMP .checkX

; Caret at address 5: explicit negative a

.check5
    LOD R1, R3, 2
    SUB R3, R2, R0
    BRH NOTZERO .checkX

    LOD R1, R6
    ADI R6, 255
    SUB R0, R6, R6
    STR R4, R6
    LDI R8, 5

; Determine whether b is implicit or explicit

.checkX
    LOD R8, R10, 3
    SUB R10, R30, R0
    BRH NOTZERO .checkX2

; Implicit b

.signb
    LOD R8, R11, 2
    SUB R11, R5, R0
    BRH NOTZERO .pos

    LDI R11, 255
    STR R4, R11, 1
    JMP .c1

.pos
    LDI R11, 1
    STR R4, R11, 1
    JMP .c1

; Check for explicit b

.checkX2
    LOD R8, R11, 4
    SUB R11, R30, R0
    BRH NOTZERO .noB

; Explicit b

.signb2
    LOD R8, R11, 2
    SUB R11, R5, R0
    BRH NOTZERO .pos2

    ; Negative explicit b
    LOD R8, R11, 3
    ADI R11, 255
    SUB R0, R11, R11
    ADI R8, 1
    JMP .c

.pos2
    ; Positive explicit b
    LOD R8, R11, 3
    ADI R11, 255
    ADI R8, 1

; Store explicit b

.c
    STR R4, R11, 1
    JMP .c1

; No b term: shift pointer back by 2
; so .c1 reads the sign and digit at R8+2 and R8+3

.noB
    ADI R8, 254
    JMP .c1

; Extract c

.c1
    LOD R8, R11, 4
    SUB R11, R5, R0
    BRH NOTZERO .posc

    ; Negative c
    LOD R8, R12, 5
    ADI R12, 255
    SUB R0, R12, R12
    STR R4, R12, 2
    JMP .end1

.posc
    ; Positive c
    LOD R8, R12, 5
    ADI R12, 255
    STR R4, R12, 2

.end1

; COORDINATES
; RAM[69] = number of valid points
; RAM[70...] = x,y pairs

; 1. Sign-extend coefficients

LDI R1, 60
LOD R1, R4
LOD R1, R6, 1
LOD R1, R8, 2

; a
LDI R3, 128
SUB R4, R3, R0
BRH CARRY .aNegative
LDI R5, 0
JMP .aDone

.aNegative
LDI R5, 255

.aDone

; b
SUB R6, R3, R0
BRH CARRY .bNegative
LDI R7, 0
JMP .bDone

.bNegative
LDI R7, 255

.bDone

; c
SUB R8, R3, R0
BRH CARRY .cNegative
LDI R9, 0
JMP .cDone

.cNegative
LDI R9, 255

.cDone

; Skip over arithmetic subroutines

JMP .start

; 2. Split 16-bit into low:high bytes
; Accumulator: R14:R15
; Operand:     R10:R11

.add16
    ADD R14, R10, R14
    BRH NOCARRY .add16High
    ADI R15, 1

.add16High
    ADD R15, R11, R15
    RET

; 3. 16-bit subtraction subroutine
; Accumulator: R14:R15
; Operand: R10:R11

.sub16
    SUB R14, R10, R14
    BRH CARRY .sub16High
    ADI R15, 255

.sub16High
    SUB R15, R11, R15
    RET

.start

; 4. y = ax^2 + bx + c for x = -5

ADD R0, R0, R14
ADD R0, R0, R15

; 25a
ADD R4, R0, R10
ADD R5, R0, R11
LDI R16, 25

.yInitA
    CAL .add16
    ADI R16, 255
    SUB R16, R0, R0
    BRH NOTZERO .yInitA

; -5b
ADD R6, R0, R10
ADD R7, R0, R11
LDI R16, 5

.yInitB
    CAL .sub16
    ADI R16, 255
    SUB R16, R0, R0
    BRH NOTZERO .yInitB

; c
ADD R8, R0, R10
ADD R9, R0, R11
CAL .add16

; Save initial y in R20:R21

ADD R14, R0, R20
ADD R15, R0, R21

; 5. Initial difference

ADD R0, R0, R14
ADD R0, R0, R15

; -9a

ADD R4, R0, R10
ADD R5, R0, R11
LDI R16, 9

.dInitA
    CAL .sub16
    ADI R16, 255
    SUB R16, R0, R0
    BRH NOTZERO .dInitA

; +b

ADD R6, R0, R10
ADD R7, R0, R11
CAL .add16

; Save d in R22:R23

ADD R14, R0, R22
ADD R15, R0, R23

; 6. Second difference a = d2/2

ADD R0, R0, R14
ADD R0, R0, R15

ADD R4, R0, R10
ADD R5, R0, R11

CAL .add16
CAL .add16

; Save d2 in R24:R25

ADD R14, R0, R24
ADD R15, R0, R25

; 7. Get (x,y) for -5 =< x =< 5 and -16 =< y =< 15

LDI R30, 16
LDI R31, 240

; Screen X starts at 11 (16 - 5)
LDI R26, 11

; RAM pointer starts at 70
LDI R27, 70

; Number of valid points
LDI R28, 0

; Exactly 11 iterations
LDI R29, 11


.sampleLoop
    ; y in range?

    ; > 255?
    SUB R21, R0, R0
    BRH ZERO .positiveY

    ; =255?
    LDI R3, 255
    SUB R21, R3, R0
    BRH ZERO .negativeY

    JMP .advance


.positiveY
    ; +y =< 15

    SUB R20, R30, R0
    BRH NOCARRY .storePoint
    JMP .advance


.negativeY
    ; y >= -16

    SUB R20, R31, R0
    BRH CARRY .storePoint
    JMP .advance


; valid stores
.storePoint

    ; Store screen X

    STR R27, R26
    ADI R27, 1

    ; Calculate screen Y = 16 + y

    LDI R12, 16
    ADD R12, R20, R13

    ; Store screen Y

    STR R27, R13
    ADI R27, 1

    ; Increase valid point count

    ADI R28, 1

; find the other 10 x

.advance

    ; y = y + d

    ADD R20, R22, R20
    BRH NOCARRY .yNoCarry
    ADI R21, 1

.yNoCarry
    ADD R21, R23, R21

    ; d = d + d2

    ADD R22, R24, R22
    BRH NOCARRY .dNoCarry
    ADI R23, 1

.dNoCarry
    ADD R23, R25, R23

    ; Next screen X

    ADI R26, 1

    ; Decrease remaining iterations

    ADI R29, 255
    SUB R29, R0, R0
    BRH NOTZERO .sampleLoop


; 8. save valid count

LDI R1, 69
STR R1, R28

; AXES
LDI R1, 240       ; X coordinate
LDI R2, 241       ; Y coordinate
LDI R3, 242       ; Draw pixel
LDI R4, 1         ; Draw command

; horizontal

LDI R5, 16        ; Fixed Y coordinate
LDI R6, 0         ; X starts at 0
LDI R7, 32        ; 32 pixels

.xAxisLoop
    STR R1, R6    ; Set X
    STR R2, R5    ; Set Y
    STR R3, R4    ; Draw

    ADI R6, 1
    ADI R7, 255
    SUB R7, R0, R0
    BRH NOTZERO .xAxisLoop

; vertical

LDI R6, 0         ; Y starts at 0
LDI R7, 32        ; 32 pixels

.yAxisLoop
    STR R1, R5    ; Set X = 16
    STR R2, R6    ; Set Y
    STR R3, R4    ; Draw

    ADI R6, 1
    ADI R7, 255
    SUB R7, R0, R0
    BRH NOTZERO .yAxisLoop

LDI R9, 245
STR R9, R4

; plotting curve using modified Bresenham
; RAM[69] = number of valid points
; RAM[70...] = X,Y coordinate pairs

; count
LDI R10, 70 
LDI R12, 69
LOD R12, R11

; none?
SUB R11, R0, R0
BRH ZERO .linesDone

; Display ports
LDI R1, 240
LDI R2, 241
LDI R3, 242
LDI R4, 1

; 1st point
LOD R10, R12
LOD R10, R13, 1
ADI R10, 2

; only 1?
LDI R21, 1
SUB R11, R21, R0
BRH ZERO .onePoint

; segments = points - 1
ADI R11, 255

; Constants
LDI R20, 2
LDI R22, 128

; 2. Next point

.segmentLoop

    ; Load next point
    LOD R10, R14
    LOD R10, R15, 1

    ; DX must equal 1
    SUB R14, R12, R16
    LDI R21, 1
    SUB R16, R21, R0
    BRH NOTZERO .skipSegment

    ; Determine direction and absolute DY
    SUB R15, R13, R17
    BRH CARRY .positiveDirection

    ; Negative direction
    LDI R19, 255
    SUB R13, R15, R17
    JMP .directionReady

.positiveDirection
    LDI R19, 1

.directionReady

    ; Horizontal special case
    SUB R17, R0, R0
    BRH ZERO .horizontal

    ; Error = 0
    LDI R18, 0

    ; 2*DY
    ADD R17, R17, R23

    ; Draw starting point
    STR R1, R12
    STR R2, R13
    STR R3, R4

    ; Exactly DY vertical steps
    ADD R17, R0, R21

.verticalLoop

    ; Error += 2
    ADD R18, R20, R18

    ; If error >= DY, move X
    SUB R18, R21, R0
    BRH NOCARRY .noMoveX

    ADI R12, 1
    SUB R18, R23, R18

.noMoveX

    ; Move Y
    ADD R13, R19, R13

    ; Draw
    STR R1, R12
    STR R2, R13
    STR R3, R4

    ; Decrease vertical steps
    ADI R17, 255
    SUB R17, R0, R0
    BRH NOTZERO .verticalLoop

    JMP .segmentFinished


.horizontal

    STR R1, R12
    STR R2, R13
    STR R3, R4

    ADD R14, R0, R12
    ADD R15, R0, R13

    JMP .segmentFinished


.segmentFinished

    ADD R14, R0, R12
    ADD R15, R0, R13
    JMP .nextSegment


.skipSegment

    ADD R14, R0, R12
    ADD R15, R0, R13

.nextSegment
    
    ADI R10, 2
    ; Decrease remaining segments
    ADI R11, 255
    SUB R11, R0, R0
    BRH NOTZERO .segmentLoop

    JMP .commitLines

.onePoint
    STR R1, R12
    STR R2, R13
    STR R3, R4

.commitLines
    LDI R9, 245
    STR R9, R4
.linesDone

HLT
