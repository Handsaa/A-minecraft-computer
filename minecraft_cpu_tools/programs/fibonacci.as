; Fibonacci: 7 updates, final pair R1=13, R2=21
; Expected final registers: R1=13, R2=21, R3=21, R4=0, R5=1
LDI R1, 0
LDI R2, 1
LDI R3, 0
LDI R4, 8
LDI R5, 1

loop:
    SUB R4, R5, R4
    BRH ZERO, done
    ADD R1, R2, R3
    ADD R2, R0, R1
    ADD R3, R0, R2
    JMP loop

done:
    HALT
