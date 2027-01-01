# Default build: the custom HEX-A board. Never infer the board when flashing.
ifneq ($(filter program%,$(MAKECMDGOALS)),)
ifeq ($(origin BOARD),undefined)
$(error Select BOARD=hex or BOARD=compact before programming; for the stock Dev Kit use MesoSphereDaisy)
endif
endif
BOARD ?= hex
ifeq ($(BOARD),hex)
C_DEFS += -DMESOSPHERE_HEX
else ifneq ($(BOARD),compact)
$(error Unknown BOARD=$(BOARD): choose hex or compact)
endif

TARGET = MesoSphere
CPP_SOURCES = src/main.cpp
override BUILD_DIR := build/$(BOARD)
C_INCLUDES += -Ifirmware/src
LIBDAISY_DIR ?= ./firmware/libDaisy
ifeq ($(wildcard firmware/seed.mk),)
$(error Missing shared firmware: run git submodule update --init --recursive)
endif
include firmware/seed.mk
$(BUILD_DIR): | build
build:
	mkdir -p $@

HOST_CXX ?= c++
.PHONY: test-hex test
test: test-hex
	$(HOST_CXX) -std=c++14 -Wall -Wextra -O2 -Isrc tests/stereo_test.cpp -o build/tests/stereo
	./build/tests/stereo
	$(HOST_CXX) -std=c++14 -Wall -Wextra -O2 -Isrc tests/navigation_test.cpp -o build/tests/navigation
	./build/tests/navigation
test-hex:
	@mkdir -p build/tests
	$(HOST_CXX) -std=c++14 -Wall -Wextra -O2 -Isrc -I$(LIBDAISY_DIR)/src \
	    tests/hex_test.cpp -x c++ $(LIBDAISY_DIR)/src/util/oled_fonts.c -o build/tests/hex
	./build/tests/hex

DIGIKEY = uv run --script pcb/MesoSphere-PCB/scripts/digikey.py
.PHONY: digikey-check digikey-alternates
digikey-check:
	$(DIGIKEY) bom
digikey-alternates:
	$(DIGIKEY) bom --alternates
