let a = 0;

if a == 0 {
    while a <= 4 {
        if a == 3 {break;}
        if a == 2 {continue;}

        a = a + 1;
    } elif a < 4 {
        a = 6;
    } else {
        a = 10;
    }

    print("hell %d", a);

} else {
    print("heaven is %d", 11);
    a = 11;
}

print("over!\n");

