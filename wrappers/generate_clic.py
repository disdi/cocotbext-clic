#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# CLIC DUT generator for cocotb testing using LiteX

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "..", "litex"))

from migen import *
from migen.fhdl.structure import ClockSignal, ResetSignal

from litex.gen import *
from litex.build.sim.platform import SimPlatform
from litex.build.generic_platform import Pins, Subsignal
from litex.soc.integration.soc_core import SoCCore
from litex.soc.integration.builder import Builder
from litex.soc.interconnect import wishbone
from litex.soc.interconnect.csr import *
from litex.soc.cores.clic import CLIC

import argparse

# IO definition for CLIC testbench
_io = [
    # Wishbone slave interface for CSR access
    ("wishbone", 0,
        Subsignal("adr",   Pins(30)),
        Subsignal("dat_r", Pins(32)),
        Subsignal("dat_w", Pins(32)),
        Subsignal("sel",   Pins(4)),
        Subsignal("cyc",   Pins(1)),
        Subsignal("stb",   Pins(1)),
        Subsignal("ack",   Pins(1)),
        Subsignal("we",    Pins(1)),
        Subsignal("cti",   Pins(3)),
        Subsignal("bte",   Pins(2)),
        Subsignal("err",   Pins(1))),
    
    # CLIC specific signals
    ("clic", 0,
        Subsignal("interrupt_inputs", Pins(16)),      # External interrupt inputs
        Subsignal("clicInterrupt",    Pins(1)),       # Interrupt output to CPU
        Subsignal("clicInterruptId",  Pins(12)),      # Interrupt ID
        Subsignal("clicInterruptPriority", Pins(8)),  # Interrupt priority
        Subsignal("clicClaim",        Pins(1)),       # Interrupt acknowledge
        Subsignal("clicThreshold",    Pins(8))),      # Interrupt threshold
    
    ("clk", 0, Pins(1)),
    ("reset", 0, Pins(1)),
]

_connectors = []


class _CRG(LiteXModule):
    """Clock and Reset Generator"""
    def __init__(self, platform):
        clk = platform.request("clk")
        rst = ~platform.request("reset")

        self.clock_domains.cd_sys = ClockDomain()

        self.comb += [
            ClockSignal("sys").eq(clk),
            ResetSignal("sys").eq(rst),
        ]


class Platform(SimPlatform):
    """Simulation platform for CLIC testing"""
    def __init__(self, toolchain="verilator"):
        SimPlatform.__init__(self, "sim",
                             _io, _connectors,
                             toolchain=toolchain)

    def create_programmer(self):
        raise ValueError("Programming is not supported")


def copy_layout_directions(source, target):
    """Update target layout direction values from source layout"""
    for i, (name, width) in enumerate(target.layout):
        found = list(filter(lambda entry: entry[0] == name, source.layout))
        assert len(found) == 1, f'Layout element not found in source: {name}'
        direction = found[0][2]
        target.layout[i] = (name, width, direction)


class CLICTestSoC(SoCCore):
    """SoC with CLIC for testing"""
    
    # CSR memory map
    csr_map = {
        "ctrl":           0,
        "crg":            1,
        "clic":           10,  # CLIC CSR base
    }

    # Memory map
    mem_map = {
        "rom":      0x00000000,
        "sram":     0x10000000,
        "csr":      0xf0c00000,  # CSR base address matching test expectations
    }

    def __init__(self, platform, output_dir="build", num_interrupts=16, **kwargs):
        self.output_dir = output_dir

        clk_freq = int(100e6)  # 100MHz
        self.submodules.crg = _CRG(platform)

        # Initialize SoC without CPU
        SoCCore.__init__(self, platform, clk_freq,
                         cpu_type=None, 
                         integrated_rom_size=0x0,
                         integrated_sram_size=0x0,
                         integrated_main_ram_size=0x0,
                         csr_address_width=14, 
                         csr_data_width=32,
                         with_uart=False, 
                         with_timer=False)

        # Create CLIC instance
        self.submodules.clic = CLIC(num_interrupts=num_interrupts, num_harts=1)
        
        # Add CSR interface for CLIC
        self.clic.add_csr_interface(self)

        # Expose wishbone slave for external access
        sim_wishbone = wishbone.Interface()
        
        # Connect wishbone to IO pins
        wb = platform.request('wishbone')
        copy_layout_directions(source=sim_wishbone, target=wb)
        self.comb += wb.connect(sim_wishbone)
        self.add_wb_master(sim_wishbone)
        
        # Connect CLIC signals to IO pins
        clic_pins = platform.request('clic')
        
        # Connect interrupt inputs
        self.comb += self.clic.interrupt_inputs.eq(clic_pins.interrupt_inputs)
        
        # Connect interrupt outputs (for single hart)
        self.comb += [
            clic_pins.clicInterrupt.eq(self.clic.clicInterrupt[0]),
            clic_pins.clicInterruptId.eq(self.clic.clicInterruptId[0]),
            clic_pins.clicInterruptPriority.eq(self.clic.clicInterruptPriority[0]),
        ]
        
        # Connect interrupt acknowledge and threshold
        self.comb += [
            self.clic.clicClaim[0].eq(clic_pins.clicClaim),
            self.clic.clicThreshold[0].eq(clic_pins.clicThreshold),
        ]


def generate(output_dir, csr_csv, num_interrupts=16):
    """Generate CLIC DUT Verilog and CSR map"""
    platform = Platform()
    soc = CLICTestSoC(platform, 
                      output_dir=output_dir,
                      num_interrupts=num_interrupts)
    
    builder = Builder(soc, 
                      output_dir=output_dir,
                      csr_csv=csr_csv, 
                      compile_software=False)
    
    vns = builder.build(run=False, build_name="dut")
    soc.do_exit(vns)


def main():
    parser = argparse.ArgumentParser(
        description="Build test file for CLIC")
    parser.add_argument('--dir',
                        metavar='DIRECTORY',
                        default='build',
                        help='Output directory (default: %(default)s)')
    parser.add_argument('--csr',
                        metavar='CSR',
                        default='csr.csv',
                        help='CSR file (default: %(default)s)')
    parser.add_argument('--num-interrupts',
                        type=int,
                        default=16,
                        help='Number of interrupts (default: %(default)s)')
    args = parser.parse_args()
    
    output_dir = args.dir
    generate(output_dir, args.csr, args.num_interrupts)

    print(f"""CLIC simulation build complete. Output files:
    {output_dir}/gateware/dut.v     Source Verilog file for Cocotb testing
    {output_dir}/csr.csv            CSR register map
    
Number of interrupts: {args.num_interrupts}
""")


if __name__ == "__main__":
    main()
