# Shared Cortex-M7 build settings. Set TARGET, CPP_SOURCES, LIBDAISY_DIR and
# any board-specific defines/build directory before including this file.
.DEFAULT_GOAL := all
ifeq ($(shell command -v arm-none-eabi-gcc 2>/dev/null),)
GCC_PATH ?= $(firstword $(wildcard $(HOME)/opt/arm-gnu-toolchain-*/bin))
endif
DEBUG = 1
OPT = -O3
USE_FATFS = 1
SYSTEM_FILES_DIR = $(LIBDAISY_DIR)/core
BOOT_BIN = $(SYSTEM_FILES_DIR)/dsy_bootloader_v6_4-extdfu-2000ms.bin
ifeq ($(wildcard $(SYSTEM_FILES_DIR)/Makefile),)
$(error Missing libDaisy: run git submodule update --init --recursive)
endif
include $(SYSTEM_FILES_DIR)/Makefile
$(BUILD_DIR)/$(TARGET).elf: $(LIBDAISY_DIR)/build/libdaisy.a
$(LIBDAISY_DIR)/build/libdaisy.a:
	$(MAKE) -C $(LIBDAISY_DIR) $(if $(GCC_PATH),GCC_PATH=$(GCC_PATH))
program-dfu: $(BUILD_DIR)/$(TARGET).bin
