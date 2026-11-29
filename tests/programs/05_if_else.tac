int x
int y
int z
x := 1
y := 2
if x < y goto L1
z := 0
goto L2
L1:
z := 1
L2:
print z
if x > y goto L3
z := 20
goto L4
L3:
z := 10
L4:
print z
ifFalse z == 20 goto L5
print 1
L5:
ifFalse z != 20 goto L6
print 999
L6:
