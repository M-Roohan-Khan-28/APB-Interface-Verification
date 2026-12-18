// Experimental implementation of the released apb_if.DUT contract.
// Invalidation masks stale words. It does not physically erase them.
`timescale 1ns/1ps
module valid_ram(apb_if.DUT apb);
    logic [31:0] payload [0:63];
    logic [63:0] valid;
    wire [5:0] word_index = apb.PADDR[7:2];
    wire store = apb.PSEL && apb.PENABLE && apb.PWRITE;

    assign apb.PREADY = 1'b1;
    assign apb.PSLVERR = 1'b0;

    always_ff @(posedge apb.PCLK or negedge apb.PRESETn) begin
        if (!apb.PRESETn)
            valid <= '0;
        else if (store)
            valid[word_index] <= 1'b1;
    end

    always_ff @(posedge apb.PCLK) begin
        if (apb.PRESETn && store)
            payload[word_index] <= apb.PWDATA;
    end

    assign apb.PRDATA = apb.PSEL && !apb.PWRITE && valid[word_index]
                       ? payload[word_index] : 32'b0;
endmodule
