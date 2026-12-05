# Build the TRNG for the TT FPGA Development Kit (iCE40UP5K-SG48, FabricFox breakout).
#   make   -> build/ro_trng.bin; copy it to the demoboard's /bitstreams/ (see test/board/)
# fpga_cells.v replaces the two GF180 ring cells with one iCE40 LUT each, so every ring
# stage is a real gate. nextpnr needs --ignore-loops because the rings are loops on purpose.
YOSYS ?= yowasp-yosys
SRC   := fpga_cells.v ../src/ring_osc.v ../src/project.v fpga_top.v
B     := build

all: $(B)/ro_trng.bin

$(B)/ro_trng.json: $(SRC)
	mkdir -p $(B)
	$(YOSYS) -q -l $(B)/yosys.log -p "read_verilog -lib +/ice40/cells_sim.v; \
	  read_verilog $(SRC); synth_ice40 -top fpga_top; delete t:\$$scopeinfo; write_json $@"

$(B)/ro_trng.asc: $(B)/ro_trng.json fabricfox.pcf
	nextpnr-ice40 --up5k --package sg48 --pcf fabricfox.pcf --json $< --asc $@ \
	  --freq 16 --ignore-loops --log $(B)/nextpnr.log
	@grep -E "ICESTORM_LC:" $(B)/nextpnr.log | tail -1

$(B)/ro_trng.bin: $(B)/ro_trng.asc
	icepack $< $@

clean:
	rm -rf $(B)
.PHONY: all clean
