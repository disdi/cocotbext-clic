#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Basic test for LiteX-generated CLIC DUT
# Tests the actual CLIC implementation from LiteX

import os
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Timer, RisingEdge, FallingEdge, ClockCycles

@cocotb.test()
async def test_clic_litex_basic(dut):
    """Test basic CLIC functionality with LiteX-generated DUT"""
    
    # Create clock (100MHz as configured in generate_clic.py)
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    
    # Reset sequence
    dut._log.info("Resetting DUT...")
    dut.reset.value = 0  # Active low reset in LiteX
    dut.io_wbs_cyc.value = 0
    dut.io_wbs_stb.value = 0
    dut.io_wbs_we.value = 0
    dut.io_wbs_adr.value = 0
    dut.io_wbs_datwr.value = 0
    dut.io_wbs_sel.value = 0xF
    dut.interrupt_inputs.value = 0
    dut.clicClaim.value = 0
    dut.clicThreshold_hart0.value = 0
    
    await ClockCycles(dut.clk, 10)
    dut.reset.value = 1  # Release reset
    await ClockCycles(dut.clk, 10)
    
    dut._log.info("DUT reset complete")
    
    # Get test mode
    test_mode = os.environ.get("test_mode", "basic")
    
    if test_mode == "basic":
        await run_basic_test(dut)
    elif test_mode == "single":
        interrupt_id = int(os.environ.get("interrupt_id", "0"))
        await test_single_interrupt(dut, interrupt_id)


async def run_basic_test(dut):
    """Run basic CLIC test sequence"""
    
    dut._log.info("Starting basic CLIC test")
    
    # CSR base address for CLIC (location 10 * 0x800 = 0x5000 in CSR space)
    # Plus 0xf0c00000 base = 0xf0c05000
    csr_base = 0xf0c05000
    
    # Test 1: Enable interrupt 0
    dut._log.info("Test 1: Enabling interrupt 0")
    
    # Write to clicintie0 (offset 0x00)
    addr = (csr_base + 0x00) >> 2  # Word-aligned address
    await write_csr(dut, addr, 1)
    
    # Test 2: Set priority for interrupt 0
    dut._log.info("Test 2: Setting priority 10 for interrupt 0")
    
    # Write to cliciprio0 (offset 0x20)
    addr = (csr_base + 0x20) >> 2
    await write_csr(dut, addr, 10)
    
    # Test 3: Trigger interrupt 0 via CSR
    dut._log.info("Test 3: Triggering interrupt 0")
    
    # Write to clicintip0 (offset 0x10) 
    addr = (csr_base + 0x10) >> 2
    await write_csr(dut, addr, 1)
    
    await ClockCycles(dut.clk, 10)
    
    # Check interrupt output
    if dut.clicInterrupt.value == 1:
        int_id = int(dut.clicInterruptId_hart0.value)
        int_prio = int(dut.clicInterruptPriority_hart0.value)
        dut._log.info(f"✓ Interrupt active! ID={int_id}, Priority={int_prio}")
    else:
        dut._log.warning("Interrupt not active yet")
    
    # Test 4: Acknowledge interrupt
    dut._log.info("Test 4: Acknowledging interrupt")
    dut.clicClaim.value = 1
    await ClockCycles(dut.clk, 2)
    dut.clicClaim.value = 0
    await ClockCycles(dut.clk, 5)
    
    # Check if cleared
    if dut.clicInterrupt.value == 0:
        dut._log.info("✓ Interrupt cleared after acknowledgment")
    else:
        dut._log.warning("Interrupt still active")
    
    dut._log.info("Basic test complete")


async def test_single_interrupt(dut, interrupt_id):
    """Test a single interrupt"""
    
    dut._log.info(f"Testing interrupt {interrupt_id}")
    
    # CSR base address
    csr_base = 0xf0c05000
    
    # Enable the interrupt
    addr = (csr_base + 0x00 + interrupt_id * 4) >> 2
    await write_csr(dut, addr, 1)
    
    # Set priority
    addr = (csr_base + 0x20 + interrupt_id * 4) >> 2
    await write_csr(dut, addr, 20 + interrupt_id)
    
    # Trigger via CSR pending bit
    addr = (csr_base + 0x10 + interrupt_id * 4) >> 2
    await write_csr(dut, addr, 1)
    
    await ClockCycles(dut.clk, 10)
    
    # Check result
    if dut.clicInterrupt.value == 1:
        int_id = int(dut.clicInterruptId_hart0.value)
        if int_id == interrupt_id:
            dut._log.info(f"✓ Correct interrupt {interrupt_id} is active")
        else:
            dut._log.error(f"Wrong interrupt active: expected {interrupt_id}, got {int_id}")
    else:
        dut._log.error(f"Interrupt {interrupt_id} not active")
    
    # Clear
    dut.clicClaim.value = 1
    await ClockCycles(dut.clk, 2)
    dut.clicClaim.value = 0
    await ClockCycles(dut.clk, 5)


async def write_csr(dut, addr, data):
    """Write to a CSR register via wishbone"""
    dut.io_wbs_cyc.value = 1
    dut.io_wbs_stb.value = 1
    dut.io_wbs_we.value = 1
    dut.io_wbs_adr.value = addr
    dut.io_wbs_datwr.value = data
    dut.io_wbs_sel.value = 0xF
    
    # Wait for acknowledgment
    for _ in range(100):
        await RisingEdge(dut.clk)
        if dut.io_wbs_ack.value == 1:
            break
    
    dut.io_wbs_cyc.value = 0
    dut.io_wbs_stb.value = 0
    await ClockCycles(dut.clk, 2)


async def read_csr(dut, addr):
    """Read from a CSR register via wishbone"""
    dut.io_wbs_cyc.value = 1
    dut.io_wbs_stb.value = 1
    dut.io_wbs_we.value = 0
    dut.io_wbs_adr.value = addr
    dut.io_wbs_sel.value = 0xF
    
    # Wait for acknowledgment
    for _ in range(100):
        await RisingEdge(dut.clk)
        if dut.io_wbs_ack.value == 1:
            data = int(dut.io_wbs_datrd.value)
            break
    else:
        data = 0
    
    dut.io_wbs_cyc.value = 0
    dut.io_wbs_stb.value = 0
    await ClockCycles(dut.clk, 2)
    
    return data