# Only the 24 HP MesoSphere custom board is supported. Reject old board flags
# rather than silently flashing a different pinout.
ifneq ($(origin BOARD),undefined)
$(error This repo builds only MesoSphere; omit BOARD. For the stock Dev Kit use MesoSphereDaisy)
endif

TARGET = MesoSphere
CPP_SOURCES = src/main.cpp
override BUILD_DIR := build/mesosphere
LIBDAISY_DIR ?= ./libDaisy
include seed.mk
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
.PHONY: digikey-check
digikey-check:
	$(DIGIKEY) bom
