int n
int d
bool safe
n := 10
d := 0
ifFalse d != 0 goto L3
t1 := n / d
if t1 > 1 goto L1
L3:
print 0
goto L2
L1:
print 1
L2:
if d == 0 goto L4
t2 := n / d
if t2 > 1 goto L4
print 0
goto L5
L4:
print 1
L5:
ifFalse d != 0 goto L6
t4 := n / d
ifFalse t4 > 1 goto L6
t3 := true
goto L7
L6:
t3 := false
L7:
safe := t3
print safe
L8:
ifFalse d < 3 goto L9
if d == 2 goto L9
t5 := d + 1
d := t5
goto L8
L9:
print d
