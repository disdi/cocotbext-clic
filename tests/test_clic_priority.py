#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# CLIC Priority Test Module

import os
import random
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Timer, RisingEdge, ClockCycles
from .clic_driver import CLICDriver
from .wb_master import WbMaster

@cocotb.test()
async def test_clic_priority(dut):
    """Test CLIC priority arbitration with multiple interrupts"""
    
    # Create clock
    clock = Clock(dut.clk, 10, units="ns")
    cocotb.start_soon(clock.start())
    
    # Initialize drivers
    wb = WbMaster(dut, test_name="test_clic_priority")
    clic = CLICDriver(dut, wb)
    
    # Reset
    await wb.reset()
    await clic.reset()
    
    # Get test parameters
    priority_mode = os.environ.get("priority_mode", "ascending")
    
    dut._log.info(f"Testing priority arbitration with {priority_mode} priorities")
    
    if priority_mode == "ascending":
        await test_ascending_priority(dut, clic)
    elif priority_mode == "descending":
        await test_descending_priority(dut, clic)
    elif priority_mode == "random":
        await test_random_priority(dut, clic)
    
async def test_ascending_priority(dut, clic):
    """Test with ascending priorities (0, 1, 2, 3...)"""
    
    interrupts = []
    for i in range(4):
        interrupts.append({
            "id": i,
            "priority": i * 10,  # 0, 10, 20, 30
            "enabled": True
        })
    
    # Configure all interrupts
    for intr in interrupts:
        await clic.configure_interrupt(
            intr["id"],
            enabled=intr["enabled"],
            priority=intr["priority"],
            trigger_type="level_high"
        )
    
    await ClockCycles(dut.clk, 5)
    
    # Trigger all interrupts
    for intr in interrupts:
        await clic.trigger_interrupt(intr["id"])
    
    await ClockCycles(dut.clk, 5)
    
    # Check that interrupt 0 is active (lowest priority value = highest priority)
    status = clic.get_active_interrupt(0)
    assert status["active"], "An interrupt should be active"
    assert status["id"] == 0, f"Interrupt 0 should be active (highest priority), got {status['id']}"
    assert status["priority"] == 0, f"Priority should be 0, got {status['priority']}"
    
    dut._log.info(f"Highest priority interrupt {status['id']} active with priority {status['priority']}")
    
    # Acknowledge and clear interrupt 0
    await clic.acknowledge_interrupt(0)
    await clic.clear_interrupt(0)
    await ClockCycles(dut.clk, 5)
    
    # Now interrupt 1 should be active
    status = clic.get_active_interrupt(0)
    assert status["active"], "Interrupt 1 should now be active"
    assert status["id"] == 1, f"Interrupt 1 should be active, got {status['id']}"
    
    dut._log.info("Priority arbitration working correctly")
    
    # Clear all remaining interrupts
    for intr in interrupts:
        await clic.clear_interrupt(intr["id"])
    
    await ClockCycles(dut.clk, 5)

async def test_descending_priority(dut, clic):
    """Test with descending priorities (30, 20, 10, 0)"""
    
    interrupts = []
    for i in range(4):
        interrupts.append({
            "id": i,
            "priority": (3 - i) * 10,  # 30, 20, 10, 0
            "enabled": True
        })
    
    # Configure all interrupts
    for intr in interrupts:
        await clic.configure_interrupt(
            intr["id"],
            enabled=intr["enabled"],
            priority=intr["priority"],
            trigger_type="level_high"
        )
    
    await ClockCycles(dut.clk, 5)
    
    # Trigger all interrupts
    for intr in interrupts:
        await clic.trigger_interrupt(intr["id"])
    
    await ClockCycles(dut.clk, 5)
    
    # Check that interrupt 3 is active (priority 0 = highest)
    status = clic.get_active_interrupt(0)
    assert status["active"], "An interrupt should be active"
    assert status["id"] == 3, f"Interrupt 3 should be active (highest priority), got {status['id']}"
    assert status["priority"] == 0, f"Priority should be 0, got {status['priority']}"
    
    dut._log.info(f"Highest priority interrupt {status['id']} active with priority {status['priority']}")
    
    # Clear all interrupts
    for intr in interrupts:
        await clic.clear_interrupt(intr["id"])
    
    await ClockCycles(dut.clk, 5)

async def test_random_priority(dut, clic):
    """Test with random priorities"""
    
    random.seed(42)  # For reproducibility
    
    interrupts = []
    priorities = random.sample(range(0, 256, 10), 4)  # 4 random priorities
    
    for i in range(4):
        interrupts.append({
            "id": i,
            "priority": priorities[i],
            "enabled": True
        })
    
    dut._log.info(f"Random priorities: {[intr['priority'] for intr in interrupts]}")
    
    # Configure all interrupts
    for intr in interrupts:
        await clic.configure_interrupt(
            intr["id"],
            enabled=intr["enabled"],
            priority=intr["priority"],
            trigger_type="level_high"
        )
    
    await ClockCycles(dut.clk, 5)
    
    # Trigger all interrupts
    for intr in interrupts:
        await clic.trigger_interrupt(intr["id"])
    
    await ClockCycles(dut.clk, 5)
    
    # Find expected highest priority interrupt
    expected = min(interrupts, key=lambda x: x["priority"])
    
    # Check active interrupt
    status = clic.get_active_interrupt(0)
    assert status["active"], "An interrupt should be active"
    assert status["id"] == expected["id"], f"Interrupt {expected['id']} should be active, got {status['id']}"
    assert status["priority"] == expected["priority"], f"Priority mismatch"
    
    dut._log.info(f"Correct highest priority interrupt {status['id']} active")
    
    # Clear all interrupts
    for intr in interrupts:
        await clic.clear_interrupt(intr["id"])
    
    await ClockCycles(dut.clk, 5)
