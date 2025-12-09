# Makefile for LiteX CLIC Cocotb Tests

# Simulator selection
SIM ?= verilator

# Python environment
PYTHON ?= python3

# Waveform generation
WAVES ?= 1

# Extra environment variables
export NO_WAVES = $(if $(filter 0,$(WAVES)),1,0)
export COCOTB_RESULTS_FILE = $(PWD)/sim_build/results.xml

# ==================== LiteX CLIC Targets ====================

# Generate LiteX CLIC DUT
generate-litex:
	$(PYTHON) wrappers/generate_clic.py --dir build_clic --csr csr_clic.csv --num-interrupts 16
	@echo "LiteX CLIC DUT generated in build_clic/gateware/dut.v"
	@echo "CSR mappings saved to csr_clic.csv"

# Copy generated files for testing
prepare-litex: generate-litex
	cp build_clic/gateware/dut.v dut_clic_litex.v
	@echo "LiteX CLIC DUT ready for testing"

# Run all LiteX CLIC tests
test-all: prepare-litex
	$(PYTHON) -m pytest test_clic_litex.py -v

# Test compilation of LiteX CLIC
test-compile: prepare-litex
	$(PYTHON) -m pytest test_clic_litex.py::test_compile_litex_clic -v

# Test basic LiteX CLIC functionality
test-basic: prepare-litex
	$(PYTHON) -m pytest test_clic_litex.py::test_litex_clic_basic -v

# Test individual interrupts (parameterized test)
test-interrupt: prepare-litex
	$(PYTHON) -m pytest test_clic_litex.py::test_litex_clic_interrupt -v

# Test priority arbitration
test-priority: prepare-litex
	$(PYTHON) -m pytest test_clic_litex.py::test_litex_clic_priority -v

# Test CSR access
test-csr: prepare-litex
	$(PYTHON) -m pytest test_clic_litex.py::test_litex_clic_csr_access -v

# ==================== Performance Test Targets ====================

# Run all performance tests
test-performance-all: prepare-litex
	$(PYTHON) -m pytest test_clic_litex.py::test_litex_clic_performance_all -v

# Test interrupt latency
test-performance-latency: prepare-litex
	$(PYTHON) -m pytest test_clic_litex.py::test_litex_clic_performance[latency] -v

# Test interrupt throughput
test-performance-throughput: prepare-litex
	$(PYTHON) -m pytest test_clic_litex.py::test_litex_clic_performance[throughput] -v

# Test priority switch time
test-performance-priority: prepare-litex
	$(PYTHON) -m pytest test_clic_litex.py::test_litex_clic_performance[priority_switch] -v

# Test acknowledgment time
test-performance-ack: prepare-litex
	$(PYTHON) -m pytest test_clic_litex.py::test_litex_clic_performance[acknowledgment] -v

# ==================== Clean Targets ====================

# Clean test artifacts
clean-test:
	rm -rf __pycache__ tests/__pycache__
	rm -rf .pytest_cache tests/.pytest_cache
	rm -rf sim_build
	rm -f *.vcd *.lxt *.fst
	rm -f results.xml

# Clean LiteX build files
clean-litex:
	rm -rf build_clic
	rm -f dut_clic_litex.v
	rm -f csr_clic.csv

# Clean everything
clean: clean-test clean-litex
	@echo "All test files cleaned"

# ==================== Help ====================

help:
	@echo "LiteX CLIC Test Makefile"
	@echo ""
	@echo "Generation targets:"
	@echo "  generate-litex   - Generate LiteX CLIC DUT"
	@echo "  prepare-litex    - Generate and copy files for testing"
	@echo ""
	@echo "Test targets:"
	@echo "  test-all         - Run all LiteX CLIC tests"
	@echo "  test-compile     - Test compilation only"
	@echo "  test-basic       - Test basic functionality"
	@echo "  test-interrupt   - Test individual interrupts"
	@echo "  test-priority    - Test priority arbitration"
	@echo "  test-csr         - Test CSR access"
	@echo ""
	@echo "Performance test targets:"
	@echo "  test-performance-all       - Run all performance tests"
	@echo "  test-performance-latency   - Test interrupt latency"
	@echo "  test-performance-throughput - Test interrupt throughput"
	@echo "  test-performance-priority  - Test priority switch time"
	@echo "  test-performance-ack       - Test acknowledgment time"
	@echo ""
	@echo "Clean targets:"
	@echo "  clean-test       - Clean test artifacts"
	@echo "  clean-litex      - Clean LiteX build files"
	@echo "  clean            - Clean everything"
	@echo ""
	@echo "Options:"
	@echo "  WAVES=1          - Enable waveform generation (default)"
	@echo "  WAVES=0          - Disable waveform generation"

.PHONY: generate-litex prepare-litex test-all test-compile test-basic test-interrupt test-priority test-csr
.PHONY: test-performance-all test-performance-latency test-performance-throughput test-performance-priority test-performance-ack
.PHONY: clean-test clean-litex clean help