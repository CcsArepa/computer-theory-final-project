int i
int j
int count
i := 1
count := 0
L1:
ifFalse i <= 3 goto L2
j := 1
L3:
ifFalse j <= i goto L4
t1 := count + 1
count := t1
t2 := j + 1
j := t2
goto L3
L4:
t3 := i + 1
i := t3
goto L1
L2:
print count
if count < 5 goto L5
if count < 10 goto L7
print 3
goto L8
L7:
print 2
L8:
goto L6
L5:
print 1
L6:
