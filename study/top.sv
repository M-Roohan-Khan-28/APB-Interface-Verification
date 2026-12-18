// Common external pin boundary for both synthesis experiments.
`timescale 1ns/1ps
module study_top(
    input wire clk, reset_n, sel, enable, wr,
    input wire [7:0] addr,
    input wire [31:0] wdata,
    output wire [31:0] rdata,
    output wire ready, err
);
    apb_if pins(clk);
    assign pins.PRESETn = reset_n;
    assign pins.PSEL = sel;
    assign pins.PENABLE = enable;
    assign pins.PWRITE = wr;
    assign pins.PADDR = addr;
    assign pins.PWDATA = wdata;
    assign rdata = pins.PRDATA;
    assign ready = pins.PREADY;
    assign err = pins.PSLVERR;
`ifdef VALID_ONLY
    valid_ram dut(pins);
`else
    apb_ram dut(pins);
`endif
endmodule
