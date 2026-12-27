# Makefile
# See https://docs.cocotb.org/en/stable/quickstart.html for more info

# defaults
SIM ?= icarus
FST ?= -fst # Use more efficient FST format
TOPLEVEL_LANG ?= verilog
SRC_DIR = $(CURDIR)/../src
PROJECT_SOURCES = project.v tinypio_spi.v tinypio_regs.v tinypio_core.v

ifneq ($(GATES),yes)

# RTL simulation:
SIM_BUILD				= sim_build/rtl
ifeq ($(TRACE_COVERAGE),yes)
COMPILE_ARGS += -DTRACE_COVERAGE
endif
CUSTOM_COMPILE_DEPS += $(SRC_DIR)/tinypio_defs.vh
VERILOG_SOURCES += $(addprefix $(SRC_DIR)/,$(PROJECT_SOURCES))

else

# Gate level simulation:
SIM_BUILD				= sim_build/gl
COMPILE_ARGS    += -DGL_TEST
COMPILE_ARGS    += -DFUNCTIONAL
COMPILE_ARGS    += -DSIM
# Cell models for the PDK in $(PDK) (ihp-sg13cmos5l or ihp-sg13g2), e.g. sg13cmos5l_stdcell.v
PDK ?= ihp-sg13cmos5l
PDK_CELL_PREFIX = $(patsubst ihp-%,%,$(PDK))
# Prefer an explicit PDK installation. Ciel stores releases under a version ID.
PDK_LIBS_REF := $(wildcard $(PDK_ROOT)/$(PDK)/libs.ref)
ifeq ($(PDK_LIBS_REF),)
PDK_LIBS_REF := $(wildcard $(PDK_ROOT)/ciel/ihp-sg13/versions/*/$(PDK)/libs.ref)
ifneq ($(words $(PDK_LIBS_REF)),1)
$(error Found $(words $(PDK_LIBS_REF)) Ciel releases for $(PDK) under $(PDK_ROOT). Set PDK_ROOT to the release directory containing $(PDK))
endif
endif
ifeq ($(SIM)/$(PDK),icarus/ihp-sg13cmos5l)
IHP_ZERO_DELAY ?= yes
endif
VERILOG_SOURCES += $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_io/verilog/$(PDK_CELL_PREFIX)_io.v
# Newer PDK versions ship the UDP (user-defined primitive) models in a separate file
VERILOG_SOURCES += $(wildcard $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_stdcell/verilog/$(PDK_CELL_PREFIX)_udp.v)
STD_MODEL = $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_stdcell/verilog/$(PDK_CELL_PREFIX)_stdcell.v
ifeq ($(IHP_ZERO_DELAY),yes)
# Icarus cannot drive the delayed inputs of IHP timing checks.
VERILOG_SOURCES += $(SIM_BUILD)/functional.v
else
VERILOG_SOURCES += $(STD_MODEL)
endif

# this gets copied in by the GDS action workflow
VERILOG_SOURCES += $(CURDIR)/gate_level_netlist.v

endif

# Allow sharing configuration between design and testbench via `include`:
COMPILE_ARGS 		+= -I$(SRC_DIR)

# Include the testbench sources:
VERILOG_SOURCES += $(CURDIR)/tb.v
TOPLEVEL = tb

# List test modules to run, separated by commas and without the .py suffix:
COCOTB_TEST_MODULES = test

# include cocotb's make rules to take care of the simulator setup
include $(shell cocotb-config --makefiles)/Makefile.sim

ifeq ($(GATES)$(IHP_ZERO_DELAY),yesyes)
$(SIM_BUILD)/functional.v: $(STD_MODEL)
	mkdir -p $(@D)
	sed -E '/^[[:space:]]*wire delayed_/s/delayed_([A-Z_]+)/delayed_\1 = \1/g' $< > $@
endif

.PHONY: formal formal-spi equivalence coverage
equivalence:
	mkdir -p sim_build/formal
	cd .. && yosys -ql test/sim_build/formal/equivalence.log test/verification/equivalence.ys
	grep "Equivalence successfully proven" sim_build/formal/equivalence.log

formal-spi:
	bash verification/spi.sh

formal: equivalence formal-spi
	bash verification/formal.sh

coverage: formal
	bash verification/generate.sh
	$(MAKE) -B SIM=icarus GATES=no TRACE_COVERAGE=yes sim
	bash verification/replay.sh
	python3 verification/report.py
