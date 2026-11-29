int a
int b
int f0
int f1
int tmp
int k
int fact
int c
int steps
int x
a := 84
b := 36
L1:
ifFalse a != b goto L2
if a > b goto L3
t1 := b - a
b := t1
goto L4
L3:
t2 := a - b
a := t2
L4:
goto L1
L2:
print a
f0 := 0
f1 := 1
k := 0
L5:
ifFalse k < 8 goto L6
print f0
t3 := f0 + f1
tmp := t3
f0 := f1
f1 := tmp
t4 := k + 1
k := t4
goto L5
L6:
fact := 1
k := 1
L7:
ifFalse k <= 10 goto L8
t5 := fact * k
fact := t5
t6 := k + 1
k := t6
goto L7
L8:
print fact
c := 27
steps := 0
L9:
ifFalse c != 1 goto L10
t7 := c / 2
t8 := t7 * 2
t9 := c - t8
if t9 == 0 goto L11
t10 := 3 * c
t11 := t10 + 1
c := t11
goto L12
L11:
t12 := c / 2
c := t12
L12:
t13 := steps + 1
steps := t13
goto L9
L10:
print steps
x := 1
int x_1
x_1 := 99
print x_1
print x
