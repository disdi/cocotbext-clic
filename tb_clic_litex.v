`timescale 1ns/1ps

// Testbench wrapper for LiteX-generated CLIC DUT
// Compatible with cocotb testing

module tb_clic (
    // Clock and reset
    input wire clk,
    input wire reset,
    
    // Wishbone interface (renamed to match cocotb expectations)
    input wire io_wbs_cyc,
    input wire io_wbs_stb,
    input wire io_wbs_we,
    input wire [29:0] io_wbs_adr,
    input wire [31:0] io_wbs_datwr,
    output wire [31:0] io_wbs_datrd,
    input wire [3:0] io_wbs_sel,
    output wire io_wbs_ack,
    
    // CLIC signals
    input wire [15:0] interrupt_inputs,
    output wire clicInterrupt,
    output wire [11:0] clicInterruptId_hart0,
    output wire [7:0] clicInterruptPriority_hart0,
    input wire clicClaim,
    input wire [7:0] clicThreshold_hart0
);

    // Internal signals for LiteX DUT connection
    wire [2:0] wishbone_cti;
    wire [1:0] wishbone_bte;
    wire wishbone_err;
    
    // Set default values for unused wishbone signals
    assign wishbone_cti = 3'b000;
    assign wishbone_bte = 2'b00;
    
    // Instantiate LiteX-generated DUT
    dut clic_dut (
        // Clock and reset
        .clk(clk),
        .reset(reset),
        
        // Wishbone interface
        .wishbone_adr(io_wbs_adr),
        .wishbone_dat_w(io_wbs_datwr),
        .wishbone_dat_r(io_wbs_datrd),
        .wishbone_sel(io_wbs_sel),
        .wishbone_cyc(io_wbs_cyc),
        .wishbone_stb(io_wbs_stb),
        .wishbone_ack(io_wbs_ack),
        .wishbone_we(io_wbs_we),
        .wishbone_cti(wishbone_cti),
        .wishbone_bte(wishbone_bte),
        .wishbone_err(wishbone_err),
        
        // CLIC signals
        .clic_interrupt_inputs(interrupt_inputs),
        .clic_clicInterrupt(clicInterrupt),
        .clic_clicInterruptId(clicInterruptId_hart0),
        .clic_clicInterruptPriority(clicInterruptPriority_hart0),
        .clic_clicClaim(clicClaim),
        .clic_clicThreshold(clicThreshold_hart0)
    );
    
    // Waveform generation
    initial begin
        $dumpfile("tb_clic.vcd");
        $dumpvars(0, tb_clic);
    end

endmodule