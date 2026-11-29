int x
int y
bool b
x := 3
y := 5
t1 := x < y
b := t1
print b
t2 := x >= y
b := t2
print b
t3 := x + 2
t4 := t3 == y
b := t4
print b
ifFalse x != y goto L1
ifFalse y > 4 goto L1
t5 := true
goto L2
L1:
t5 := false
L2:
b := t5
print b
if x > y goto L5
if y == 5 goto L3
L5:
t6 := true
goto L4
L3:
t6 := false
L4:
b := t6
print b
t7 := !b
b := t7
print b
t8 := true == false
b := t8
print b
