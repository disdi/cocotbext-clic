# -*- coding: utf-8 -*-

# Copyright (C) 2022 Antmicro
#
# http://www.apache.org/licenses-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# SPDX-License-Identifier: Apache-2.0

import inspect

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Timer, RisingEdge, FallingEdge, ClockCycles
from cocotb.types import LogicArray

from cocotbext.wishbone.driver import WishboneMaster, WBOp


def dump(obj):
    for attr in dir(obj):
        if not attr.startswith("__"):
            if getattr(obj, attr) is None:
                print("%s = None, " % (attr), end="")
            elif attr in ("adr, datrd, datwr"):
                print("%s = 0x%08x, " % (attr, getattr(obj, attr)), end="")
            else:
                print("%s = %r, " % (attr, getattr(obj, attr)), end="")
    print("")


def wrap_bitmask(bte):
    wrap_modulo = (2 << bte) if (bte > 0) else 1
    return wrap_modulo - 1


def inc_adr_gen(adr, length, mask):
    addresses = []
    adr_base = adr & (~mask)
    cnt_offset = adr & mask

    for i in range(length):
        # lsb = counter + offset, overflow ignored
        offset_lsb = (i + cnt_offset) & mask
        # msb = counter value without wrapped bytes
        offset_msb = i & (~mask)
        addresses.append(adr_base + offset_msb + offset_lsb)

    return addresses


class WbMaster(object):
    def __init__(self, dut, **kwargs):
        self.dut = dut
        self.wbs = WishboneMaster(
            self.dut,
            "io_wbs",
            self.dut.clk,
            width=32,    # size of data bus
            timeout=10,  # in clock cycle number
        )

        # Set the signal "test_name" to match this test if it exists
        if hasattr(self.dut, "test_name"):
            test_name = kwargs.get("test_name", inspect.stack()[1][3])
            # Encode name into 4096-bit vector using LogicArray (cocotb 2.x style)
            # 4096 bits = 512 bytes
            test_bytes = test_name.encode("ascii", "ignore")[:512]
            test_bytes = test_bytes.ljust(512, b"\0")
            tn = LogicArray.from_bytes(test_bytes, byteorder="big")
            self.dut.test_name.value = tn

    async def reset(self):
        # Only reset signals that exist
        if hasattr(self.dut, "io_fifo_dat_rx"):
            self.dut.io_fifo_dat_rx.value = 0
        if hasattr(self.dut, "io_fifo_stb_rx"):
            self.dut.io_fifo_stb_rx.value = 0
        if hasattr(self.dut, "io_fifo_stb_tx"):
            self.dut.io_fifo_stb_tx.value = 0
        if hasattr(self.dut, "io_sram_adr"):
            self.dut.io_sram_adr.value = 0
        if hasattr(self.dut, "io_sram_datwr"):
            self.dut.io_sram_datwr.value = 0
        if hasattr(self.dut, "io_sram_we"):
            self.dut.io_sram_we.value = 0
        
        # Standard reset sequence
        if hasattr(self.dut, "reset"):
            self.dut.reset.value = 1
            await ClockCycles(self.dut.clk, 3)
            self.dut.reset.value = 0
            await ClockCycles(self.dut.clk, 3)

    async def wb_classic_cycle(self, requests, idle=0, acktimeout=1):
        adr_shift = self.wbs._width // 8

        if not isinstance(requests, list):
            raise AssertionError("classic cycle: requests is not a list")
        if len(requests) < 1:
            raise AssertionError("classic cycle: no elements on requests list")

        ops = []
        for req in requests:
            ops.append(
                WBOp(
                    req[0] // adr_shift,
                    req[1],
                    idle=idle,
                    sel=None,
                    acktimeout=acktimeout,
                )
            )

        responses = await self.wbs.send_cycle(ops)
        return responses

    async def wb_const_adr_burst_cycle(self, adr, data, idle=0, acktimeout=1, end=None):
        adr_shift = self.wbs._width // 8

        if not isinstance(data, list):
            raise AssertionError("burst cycle: data is not a list")
        if len(data) < 1:
            raise AssertionError("burst cycle: no elements on data list")

        ops = []
        for word in data:
            ops.append(
                WBOp(
                    adr // adr_shift,
                    word,
                    idle=idle,
                    sel=None,
                    acktimeout=acktimeout,
                    cti=0b001,
                )
            )
        # last request ends with End-of-Burst to inform slave that it can terminate
        # current data phase
        ops[-1].cti = 0b111
        if isinstance(end, tuple):
            ops.append(
                WBOp(
                    end[0] // adr_shift,
                    end[1],
                    idle=idle,
                    sel=None,
                    acktimeout=acktimeout,
                    cti=0b111,
                )
            )

        responses = await self.wbs.send_cycle(ops)
        return responses

    async def fifo_write(self, data):
        if not isinstance(data, list):
            raise AssertionError("FIFO RX write: data is not a list")
        if len(data) < 1:
            raise AssertionError("FIFO RX write: data is empty")

        for word in data:
            # TODO: stall or throw when FIFO is full
            self.dut.io_fifo_dat_rx.value = word
            self.dut.io_fifo_stb_rx.value = 1
            await ClockCycles(self.dut.clk, 1)
            self.dut.io_fifo_stb_rx.value = 0
            await ClockCycles(self.dut.clk, 1)
            self.dut.io_fifo_dat_rx.value = 0
            self.dut._log.debug(
                "fifo write: {}".format(self.dut.io_fifo_dat_rx.value)
            )

    async def fifo_read(self, length):
        if length < 1:
            raise AssertionError("FIFO TX read: length == 0")

        stream = []
        for _ in range(length):
            # TODO: stall or throw when FIFO is empty
            stream.append(self.dut.io_fifo_dat_tx.value)
            self.dut.io_fifo_stb_tx.value = 1
            await ClockCycles(self.dut.clk, 1)
            self.dut.io_fifo_stb_tx.value = 0
            await ClockCycles(self.dut.clk, 1)
            self.dut._log.debug(
                "fifo read: {}".format(self.dut.io_fifo_dat_tx.value)
            )

        return stream

    async def sram_read(self, addr, length, mask=0):
        if length < 1:
            raise AssertionError("SRAM ext. read: lenght == 0")

        adr_shift = self.wbs._width // 8
        adrs = inc_adr_gen(addr // adr_shift, length, mask)

        words = []
        for i in range(length):
            self.dut.io_sram_we.value = 0
            self.dut.io_sram_adr.value = adrs[i]
            await ClockCycles(self.dut.clk, 2)
            words.append(self.dut.io_sram_datrd.value)
            await ClockCycles(self.dut.clk, 2)
            self.dut._log.debug(
                "sram read: {:08x} @ {:08x}".format(
                    int(self.dut.io_sram_datrd.value),
                    int(self.dut.io_sram_adr.value) * adr_shift,
                )
            )

        return words

    async def sram_write(self, addr, data, mask=0):
        if not isinstance(data, list):
            raise AssertionError("SRAM ext. write: data is not a list")
        if len(data) < 1:
            raise AssertionError(
                "SRAM ext. write: data list doesn't have any elements"
            )

        adr_shift = self.wbs._width // 8
        adrs = inc_adr_gen(addr // adr_shift, len(data), mask)

        for i in range(len(data)):
            self.dut.io_sram_adr.value = adrs[i]
            # Assign plain int; no BinaryValue dependency
            self.dut.io_sram_datwr.value = data[i]
            self.dut.io_sram_we.value = 1
            await ClockCycles(self.dut.clk, 1)
            self.dut.io_sram_we.value = 0
            await ClockCycles(self.dut.clk, 1)
            self.dut._log.debug(
                "sram write: {:08x} @ {:08x}".format(
                    int(self.dut.io_sram_datwr.value),
                    int(self.dut.io_sram_adr.value) * adr_shift,
                )
            )

    async def wb_inc_adr_burst_cycle(
        self, adr, data, idle=0, acktimeout=1, bte=0b00, end=None
    ):
        adr_shift = self.wbs._width // 8

        if not isinstance(data, list):
            raise AssertionError("burst cycle: data is not a list")
        if len(data) < 1:
            raise AssertionError(
                "burst cycle: data list doesn't have any elements"
            )

        wrap_mask = wrap_bitmask(bte)
        adrs = inc_adr_gen(adr // adr_shift, len(data), wrap_mask)

        ops = []
        for i in range(len(data)):
            ops.append(
                WBOp(
                    adrs[i],
                    data[i],
                    idle=idle,
                    sel=None,
                    acktimeout=acktimeout,
                    cti=0b010,
                    bte=bte,
                )
            )
        # last request ends with End-of-Burst to inform slave that it can terminate
        # current data phase
        ops[-1].cti = 0b111
        if isinstance(end, tuple):
            ops.append(
                WBOp(
                    end[0] // adr_shift,
                    end[1],
                    idle=idle,
                    sel=None,
                    acktimeout=acktimeout,
                    cti=0b111,
                    bte=bte,
                )
            )

        responses = await self.wbs.send_cycle(ops)
        return responses

    def count_cycles(self, responses):
        # count cycles used for request
        cycle_len = 0
        for res in responses:
            cycle_len = cycle_len + res.waitAck + 2
        self.dut._log.info(
            "{} clock cycles spent on Wishbone cycle".format(cycle_len)
        )
