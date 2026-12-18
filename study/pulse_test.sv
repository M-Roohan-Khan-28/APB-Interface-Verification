// Pin-only checks of a reset pulse with no rising clock inside it.
`timescale 1ns/1ps
module pulse_test;
    bit clk, reset_n, sel, enable, wr;
    bit [7:0] addr;
    bit [31:0] wdata;
    wire [31:0] rdata;
    wire ready, err;
    int checks, writes, reads;
    study_top dut(.*);
    always #5 clk = !clk;

    task automatic check(input logic [31:0] expected, input string phase);
        if ({ready,err,rdata} !== {2'b10,expected})
            $fatal(1,"PULSE_MISMATCH %s addr=%02h expected=%08h actual=%08h ready=%b err=%b",
                   phase,addr,expected,rdata,ready,err);
        checks++;
    endtask

    task automatic transfer(input bit writing, input bit [7:0] address,
                            input bit [31:0] value);
        @(negedge clk);
        sel=1; enable=0; wr=writing; addr=address; wdata=writing ? value : 0;
        #1; check(writing ? 0 : value,"setup");
        @(negedge clk);
        enable=1;
        #1; check(writing ? 0 : value,"access");
        @(posedge clk); #1;
        check(writing ? 0 : value,"accepted");
        if (writing) writes++; else reads++;
    endtask

    initial begin
        reset_n=0;
        repeat(2) @(posedge clk);
        #1; reset_n=1;
        for(int i=0;i<64;i++) transfer(1,4*i,32'hA5610001+2*i);
        for(int i=0;i<64;i++) transfer(0,4*i+3,32'hA5610001+2*i);
        // A selected read exposes the last nonzero payload. Abort in SETUP.
        @(negedge clk); enable=0; addr=8'hfd;
        #1; check(32'hA561007F,"before");
        #1; reset_n=0;
        #1; check(0,"asserted");
        sel=0;
        #1; reset_n=1;
        @(posedge clk); #1; check(0,"idle");
        for(int i=0;i<256;i++) transfer(0,i,0);
        transfer(1,8'h83,32'h5A5A1234);
        for(int i=0;i<256;i++) transfer(0,i,i/4==32 ? 32'h5A5A1234 : 0);
        if (checks!=1926 || writes!=65 || reads!=576) $fatal(1,"PULSE_COUNT");
        $display("PULSE_PASS checks=%0d writes=%0d reads=%0d",checks,writes,reads);
        $finish;
    end
    initial #50000 $fatal(1,"PULSE_TIMEOUT");
endmodule
