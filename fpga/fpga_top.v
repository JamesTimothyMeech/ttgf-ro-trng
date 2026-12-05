// fpga_top.v -- the micro-tile TRNG on the TT FPGA Development Kit (FabricFox, iCE40UP5K).
// A micro tile has no uio pins, so they are left undriven.
`default_nettype none
module fpga_top (
    input  wire       clk, rst_n,
    input  wire [7:0] ui_in,
    output wire [7:0] uo_out,
    inout  wire [7:0] uio,
    output wire [2:0] rgb
);
    tt_um_jamestimothymeech_ro_trng u_tt (.ui_in(ui_in), .uo_out(uo_out), .clk(clk), .rst_n(rst_n));
    assign uio = 8'bzzzz_zzzz;
    assign rgb = {2'b11, ~ui_in[0]};   // green LED while RUN is high
endmodule
