int n
int d
int rem
int found
bool isPrime
n := 2
found := 0
L1:
ifFalse n < 30 goto L2
isPrime := true
d := 2
L3:
t1 := d * d
ifFalse t1 <= n goto L4
ifFalse isPrime goto L4
t2 := n / d
t3 := t2 * d
t4 := n - t3
rem := t4
ifFalse rem == 0 goto L5
isPrime := false
L5:
t5 := d + 1
d := t5
goto L3
L4:
ifFalse isPrime goto L6
print n
t6 := found + 1
found := t6
L6:
t7 := n + 1
n := t7
goto L1
L2:
print found
