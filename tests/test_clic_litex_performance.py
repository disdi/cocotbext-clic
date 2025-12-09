#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Performance tests for LiteX CLIC
# Measures interrupt latency, response times, and throughput

import os
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Timer, RisingEdge, FallingEdge, ClockCycles, with_timeout
from cocotb.utils import get_sim_time
import statistics

@cocotb.test()
async def test_clic_performance(dut):
    """Main performance test suite for CLIC"""
    
    # Create clock (100MHz = 10ns period)
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    
    # Reset
    await reset_dut(dut)
    
    # Get test mode
    test_mode = os.environ.get("perf_test", "latency")
    
    if test_mode == "latency":
        await measure_interrupt_latency(dut)
    elif test_mode == "throughput":
        await measure_interrupt_throughput(dut)
    elif test_mode == "priority_switch":
        await measure_priority_switch_time(dut)
    elif test_mode == "acknowledgment":
        await measure_acknowledgment_time(dut)
    elif test_mode == "all":
        await run_all_performance_tests(dut)


async def reset_dut(dut):
    """Reset the DUT"""
    dut._log.info("Resetting DUT...")
    dut.reset.value = 0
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
    dut.reset.value = 1
    await ClockCycles(dut.clk, 10)
    
    dut._log.info("Reset complete")


async def measure_interrupt_latency(dut):
    """Measure latency from interrupt trigger to active signal"""
    
    dut._log.info("=== Measuring Interrupt Latency ===")
    
    # CSR base address
    csr_base = 0xf0c05000
    latencies = []
    
    # Test multiple interrupts to get statistics
    for interrupt_id in range(4):
        # Enable and configure interrupt
        addr = (csr_base + 0x00 + interrupt_id * 4) >> 2  # Enable
        await write_csr(dut, addr, 1)
        
        addr = (csr_base + 0x80 + interrupt_id * 4) >> 2  # Priority
        await write_csr(dut, addr, 10)
        
        # Measure latency for multiple triggers
        for _ in range(10):
            # Clear any pending interrupt
            dut.clicClaim.value = 1
            await ClockCycles(dut.clk, 1)
            dut.clicClaim.value = 0
            await ClockCycles(dut.clk, 5)
            
            # Record start time and trigger interrupt
            start_time = get_sim_time('ns')
            
            # Trigger via CSR pending bit
            addr = (csr_base + 0x40 + interrupt_id * 4) >> 2
            await write_csr_no_wait(dut, addr, 1)
            
            # Wait for interrupt to become active
            while dut.clicInterrupt.value != 1:
                await RisingEdge(dut.clk)
            
            end_time = get_sim_time('ns')
            latency = end_time - start_time
            latencies.append(latency)
            
            # Clear interrupt
            dut.clicClaim.value = 1
            await ClockCycles(dut.clk, 1)
            dut.clicClaim.value = 0
            await ClockCycles(dut.clk, 5)
    
    # Calculate statistics
    avg_latency = statistics.mean(latencies)
    min_latency = min(latencies)
    max_latency = max(latencies)
    std_dev = statistics.stdev(latencies) if len(latencies) > 1 else 0
    
    dut._log.info(f"Interrupt Latency Results:")
    dut._log.info(f"  Average: {avg_latency:.1f} ns")
    dut._log.info(f"  Minimum: {min_latency:.1f} ns")
    dut._log.info(f"  Maximum: {max_latency:.1f} ns")
    dut._log.info(f"  Std Dev: {std_dev:.1f} ns")
    dut._log.info(f"  Samples: {len(latencies)}")
    
    # Performance assertions
    assert avg_latency < 100, f"Average latency {avg_latency}ns exceeds 100ns requirement"
    assert max_latency < 150, f"Maximum latency {max_latency}ns exceeds 150ns requirement"


async def measure_interrupt_throughput(dut):
    """Measure how many interrupts can be processed per second"""
    
    dut._log.info("=== Measuring Interrupt Throughput ===")
    
    # CSR base address
    csr_base = 0xf0c05000
    
    # Enable interrupt 0
    addr = (csr_base + 0x00) >> 2
    await write_csr(dut, addr, 1)
    
    # Set priority
    addr = (csr_base + 0x80) >> 2
    await write_csr(dut, addr, 10)
    
    # Measure for 1000 clock cycles (10 microseconds at 100MHz)
    start_time = get_sim_time('ns')
    interrupt_count = 0
    test_duration_ns = 10000  # 10 microseconds
    
    while (get_sim_time('ns') - start_time) < test_duration_ns:
        # Trigger interrupt
        addr = (csr_base + 0x40) >> 2
        await write_csr_no_wait(dut, addr, 1)
        
        # Wait for interrupt
        while dut.clicInterrupt.value != 1:
            await RisingEdge(dut.clk)
        
        # Acknowledge immediately
        dut.clicClaim.value = 1
        await ClockCycles(dut.clk, 1)
        dut.clicClaim.value = 0
        
        # Wait for clear
        while dut.clicInterrupt.value != 0:
            await RisingEdge(dut.clk)
        
        interrupt_count += 1
    
    end_time = get_sim_time('ns')
    duration_us = (end_time - start_time) / 1000
    throughput = (interrupt_count * 1000000) / (end_time - start_time)  # Interrupts per microsecond -> per second
    
    dut._log.info(f"Interrupt Throughput Results:")
    dut._log.info(f"  Interrupts processed: {interrupt_count}")
    dut._log.info(f"  Duration: {duration_us:.2f} µs")
    dut._log.info(f"  Throughput: {throughput:.2f} interrupts/second")
    dut._log.info(f"  Average time per interrupt: {(end_time - start_time)/interrupt_count:.1f} ns")


async def measure_priority_switch_time(dut):
    """Measure time to switch between different priority interrupts"""
    
    dut._log.info("=== Measuring Priority Switch Time ===")
    
    csr_base = 0xf0c05000
    switch_times = []
    
    # Configure two interrupts with different priorities
    # Interrupt 0: Low priority (20)
    addr = (csr_base + 0x00) >> 2
    await write_csr(dut, addr, 1)
    addr = (csr_base + 0x80) >> 2
    await write_csr(dut, addr, 20)
    
    # Interrupt 1: High priority (10)
    addr = (csr_base + 0x04) >> 2
    await write_csr(dut, addr, 1)
    addr = (csr_base + 0x84) >> 2
    await write_csr(dut, addr, 10)
    
    for _ in range(10):
        # Trigger low priority interrupt first
        addr = (csr_base + 0x40) >> 2
        await write_csr(dut, addr, 1)
        
        # Wait for it to become active
        while dut.clicInterrupt.value != 1:
            await RisingEdge(dut.clk)
        
        assert int(dut.clicInterruptId_hart0.value) == 0, "Low priority interrupt should be active"
        
        # Now trigger high priority interrupt and measure switch time
        start_time = get_sim_time('ns')
        addr = (csr_base + 0x44) >> 2
        await write_csr_no_wait(dut, addr, 1)
        
        # Wait for priority switch (interrupt ID should change to 1)
        while int(dut.clicInterruptId_hart0.value) != 1:
            await RisingEdge(dut.clk)
        
        end_time = get_sim_time('ns')
        switch_time = end_time - start_time
        switch_times.append(switch_time)
        
        # Clear both interrupts
        dut.clicClaim.value = 1
        await ClockCycles(dut.clk, 1)
        dut.clicClaim.value = 0
        
        # Clear pending bits
        addr = (csr_base + 0x40) >> 2
        await write_csr(dut, addr, 0)
        addr = (csr_base + 0x44) >> 2
        await write_csr(dut, addr, 0)
        
        await ClockCycles(dut.clk, 10)
    
    avg_switch = statistics.mean(switch_times)
    min_switch = min(switch_times)
    max_switch = max(switch_times)
    
    dut._log.info(f"Priority Switch Time Results:")
    dut._log.info(f"  Average: {avg_switch:.1f} ns")
    dut._log.info(f"  Minimum: {min_switch:.1f} ns")
    dut._log.info(f"  Maximum: {max_switch:.1f} ns")
    
    assert avg_switch < 50, f"Average switch time {avg_switch}ns exceeds 50ns requirement"


async def measure_acknowledgment_time(dut):
    """Measure time from claim signal to interrupt clear"""
    
    dut._log.info("=== Measuring Acknowledgment Time ===")
    
    csr_base = 0xf0c05000
    ack_times = []
    
    # Enable interrupt 0
    addr = (csr_base + 0x00) >> 2
    await write_csr(dut, addr, 1)
    addr = (csr_base + 0x80) >> 2
    await write_csr(dut, addr, 10)
    
    for _ in range(10):
        # Trigger interrupt
        addr = (csr_base + 0x40) >> 2
        await write_csr(dut, addr, 1)
        
        # Wait for interrupt to become active
        while dut.clicInterrupt.value != 1:
            await RisingEdge(dut.clk)
        
        # Measure acknowledgment time
        start_time = get_sim_time('ns')
        dut.clicClaim.value = 1
        
        # Wait one cycle for claim
        await ClockCycles(dut.clk, 1)
        dut.clicClaim.value = 0
        
        # Wait for interrupt to clear
        while dut.clicInterrupt.value != 0:
            await RisingEdge(dut.clk)
        
        end_time = get_sim_time('ns')
        ack_time = end_time - start_time
        ack_times.append(ack_time)
        
        await ClockCycles(dut.clk, 10)
    
    avg_ack = statistics.mean(ack_times)
    min_ack = min(ack_times)
    max_ack = max(ack_times)
    
    dut._log.info(f"Acknowledgment Time Results:")
    dut._log.info(f"  Average: {avg_ack:.1f} ns")
    dut._log.info(f"  Minimum: {min_ack:.1f} ns")
    dut._log.info(f"  Maximum: {max_ack:.1f} ns")
    
    assert avg_ack < 30, f"Average acknowledgment time {avg_ack}ns exceeds 30ns requirement"


async def run_all_performance_tests(dut):
    """Run all performance tests"""
    
    dut._log.info("=" * 60)
    dut._log.info("CLIC PERFORMANCE TEST SUITE")
    dut._log.info("=" * 60)
    
    await measure_interrupt_latency(dut)
    await reset_dut(dut)
    
    await measure_interrupt_throughput(dut)
    await reset_dut(dut)
    
    await measure_priority_switch_time(dut)
    await reset_dut(dut)
    
    await measure_acknowledgment_time(dut)
    
    dut._log.info("=" * 60)
    dut._log.info("ALL PERFORMANCE TESTS COMPLETED SUCCESSFULLY")
    dut._log.info("=" * 60)


async def write_csr(dut, addr, data):
    """Write to CSR with acknowledgment wait"""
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


async def write_csr_no_wait(dut, addr, data):
    """Write to CSR without waiting (for timing measurements)"""
    dut.io_wbs_cyc.value = 1
    dut.io_wbs_stb.value = 1
    dut.io_wbs_we.value = 1
    dut.io_wbs_adr.value = addr
    dut.io_wbs_datwr.value = data
    dut.io_wbs_sel.value = 0xF