// fpga_cells.v -- the two GF180 cells used by ring_osc.v, as one iCE40 LUT each, for the
// TT FPGA Development Kit only. (* keep *) stops yosys merging the ring into fewer LUTs,
// so every stage stays a real gate and the ring keeps its length.
`default_nettype none
module gf180mcu_fd_sc_mcu7t5v0__inv_1 (input wire I, output wire ZN);
    (* keep *) SB_LUT4 #(.LUT_INIT(16'h5555)) lut (.I0(I), .I1(1'b0), .I2(1'b0), .I3(1'b0), .O(ZN));
endmodule
module gf180mcu_fd_sc_mcu7t5v0__nand2_1 (input wire A1, input wire A2, output wire ZN);
    (* keep *) SB_LUT4 #(.LUT_INIT(16'h7777)) lut (.I0(A1), .I1(A2), .I2(1'b0), .I3(1'b0), .O(ZN));
endmodule
