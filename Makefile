# Project Name
TARGET = MesoShatter

# Prefer the toolchain on PATH, then an ARM GNU installation under ~/opt.
# Override with make GCC_PATH=/path/to/toolchain/bin when needed.
ifeq ($(shell command -v arm-none-eabi-gcc 2>/dev/null),)
GCC_PATH ?= $(firstword $(wildcard $(HOME)/opt/arm-gnu-toolchain-*/bin))
endif

# Configure for debugging
# common configurations:
# use DEBUG = 1 and OPT = -Og for debugging
# or DEBUG = 0 and OPT = -O3 for performance
DEBUG = 1
# Keep the oversampled stereo engine optimized even with debug symbols.
OPT = -O3

# (optional) Use bootloader
# APP_TYPE=BOOT_SRAM

# Sources
CPP_SOURCES = src/main.cpp

LIBDAISY_DIR = ./libDaisy

# (optional) Add DaisySP
# DAISYSP_DIR = ../../DaisySP
# USE_DAISYSP_LGPL=1

# (optional) Includes FatFS source files within project.
USE_FATFS = 1

# Core location, and generic Makefile.
SYSTEM_FILES_DIR = $(LIBDAISY_DIR)/core

BOOT_BIN=$(SYSTEM_FILES_DIR)/dsy_bootloader_v6_4-extdfu-2000ms.bin

# Keep compact-carrier objects separate from the original Dev Kit build.
ifeq ($(BOARD),compact)
C_DEFS += -DMESOSHATTER_COMPACT
override BUILD_DIR := build/compact
endif

include $(SYSTEM_FILES_DIR)/Makefile

ifeq ($(BOARD),compact)
$(BUILD_DIR): | build
build:
	mkdir -p $@
endif

# Build libDaisy on the first application build.
$(BUILD_DIR)/$(TARGET).elf: $(LIBDAISY_DIR)/build/libdaisy.a

$(LIBDAISY_DIR)/build/libdaisy.a:
	$(MAKE) -C $(LIBDAISY_DIR) $(if $(GCC_PATH),GCC_PATH=$(GCC_PATH))

# Read-only product checks. These never upload a list or modify the board BOM.
DIGIKEY = uv run --script pcb/MesoShatter-PCB/scripts/digikey.py
.PHONY: digikey-check digikey-alternates
digikey-check:
	$(DIGIKEY) bom
digikey-alternates:
	$(DIGIKEY) bom --alternates
