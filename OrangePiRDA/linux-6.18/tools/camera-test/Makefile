# On a PC: make KERNEL=<built kernel tree> ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf-
obj-m := fakecam.o fakesensor.o

all:
	$(MAKE) -C $(KERNEL) M=$(CURDIR) modules
	$(CROSS_COMPILE)gcc -O2 -Wall -static -o camtest camtest.c

clean:
	$(MAKE) -C $(KERNEL) M=$(CURDIR) clean
	$(RM) camtest

.PHONY: all clean
