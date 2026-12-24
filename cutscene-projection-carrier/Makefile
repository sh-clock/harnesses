# host build: the PORT's own unity source (the real playback_step) + the disc DMS files
PORT ?= ../../poc/src/fog_poc.c
CC   ?= cc
CFLAGS = -O2 -std=c99 -w -DPORT='"'$(abspath $(PORT))'"'

all: carrier
carrier: carrier.c paths.h
	$(CC) $(CFLAGS) -o $@ $< -lm
clean:
	rm -f carrier
