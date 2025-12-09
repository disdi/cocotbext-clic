#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Test suite for LiteX-generated CLIC DUT
# Uses the CLIC implementation from LiteX

import os
import pytest
from cocotb_test.simulator import run

# Read CSR configuration
def read_csr_file(filename="csr_clic.csv"):
    """Read CSR configuration from the LiteX-generated CSV file"""
    import csv
    csr_data = {}
    if os.path.exists(filename):
        with open(filename, 'r') as f:
            reader = csv.reader(f)
            for row in reader:
                if row and not row[0].startswith('#'):
                    if row[0] == 'csr_register':
                        # Parse CSR register entries
                        name = row[1]
                        addr = int(row[2], 16) if row[2].startswith('0x') else int(row[2])
                        csr_data[name] = addr
    return csr_data

# Environment setup
no_waves = int(os.environ.get("NO_WAVES", "0"))
csr_data = read_csr_file("csr_clic.csv")

@pytest.mark.compile
def test_compile_litex_clic():
    """Compile LiteX CLIC test module"""
    run(
        verilog_sources=["dut_clic_litex.v", "tb_clic_litex.v"],
        toplevel="tb_clic",
        module="tests.test_clic_litex_basic",
        compile_only=True,
    )

def test_litex_clic_basic():
    """Test basic CLIC functionality with LiteX DUT"""
    extra_env = {
        "test_mode": "basic",
    }
    run(
        verilog_sources=["dut_clic_litex.v", "tb_clic_litex.v"],
        toplevel="tb_clic",
        module="tests.test_clic_litex_basic",
        extra_env=extra_env,
        waves=not no_waves,
        sim_build="sim_build",
        work_dir="sim_build",
    )

@pytest.mark.parametrize("interrupt_id", [0, 1, 2, 3])
def test_litex_clic_interrupt(interrupt_id):
    """Test individual interrupt handling"""
    extra_env = {
        "test_mode": "single",
        "interrupt_id": str(interrupt_id),
    }
    run(
        verilog_sources=["dut_clic_litex.v", "tb_clic_litex.v"],
        toplevel="tb_clic",
        module="tests.test_clic_litex_basic",
        extra_env=extra_env,
        waves=not no_waves,
        sim_build="sim_build",
        work_dir="sim_build",
    )

def test_litex_clic_priority():
    """Test interrupt priority arbitration"""
    extra_env = {
        "test_mode": "priority",
    }
    run(
        verilog_sources=["dut_clic_litex.v", "tb_clic_litex.v"],
        toplevel="tb_clic",
        module="tests.test_clic_litex_priority",
        extra_env=extra_env,
        waves=not no_waves,
        sim_build="sim_build",
        work_dir="sim_build",
    )

def test_litex_clic_csr_access():
    """Test CSR register access"""
    extra_env = {
        "test_mode": "csr",
        "csr_base": "0xf0c00000",
    }
    run(
        verilog_sources=["dut_clic_litex.v", "tb_clic_litex.v"],
        toplevel="tb_clic",
        module="tests.test_clic_litex_csr",
        extra_env=extra_env,
        waves=not no_waves,
        sim_build="sim_build",
        work_dir="sim_build",
    )

# ==================== Performance Tests ====================

@pytest.mark.parametrize("perf_test", ["latency", "throughput", "priority_switch", "acknowledgment"])
def test_litex_clic_performance(perf_test):
    """Test CLIC performance metrics"""
    extra_env = {
        "perf_test": perf_test,
    }
    run(
        verilog_sources=["dut_clic_litex.v", "tb_clic_litex.v"],
        toplevel="tb_clic",
        module="tests.test_clic_litex_performance",
        extra_env=extra_env,
        waves=not no_waves,
        sim_build="sim_build",
        work_dir="sim_build",
    )

def test_litex_clic_performance_all():
    """Run all CLIC performance tests"""
    extra_env = {
        "perf_test": "all",
    }
    run(
        verilog_sources=["dut_clic_litex.v", "tb_clic_litex.v"],
        toplevel="tb_clic",
        module="tests.test_clic_litex_performance",
        extra_env=extra_env,
        waves=not no_waves,
        sim_build="sim_build",
        work_dir="sim_build",
    )
