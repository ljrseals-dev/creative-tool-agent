# dc-sdk top-level Makefile
# Uses kos-cc (provided by KallistiOS / DreamSDK)

# Default target
.PHONY: all clean examples cdi help

# Assume KOS environment has been sourced (or DreamSDK Shell is active)
# KOS_BASE should point to the kos/ directory after setup

all: examples

examples:
	@echo "==> Building examples (requires sourced environ.sh / DreamSDK Shell)"
	@if [ -d examples/hello ]; then \
		$(MAKE) -C examples/hello; \
	else \
		echo "No examples/hello yet – create one or copy from kos/examples"; \
	fi

# Attempt to produce a CDI if the tools are available
cdi: examples
	@echo "==> Attempting CDI generation"
	@if command -v mkdcdisc >/dev/null 2>&1; then \
		echo "Using mkdcdisc"; \
		# Example: mkdcdisc -e examples/hello/hello.elf -o examples/hello/hello.cdi \
	elif command -v makedisc >/dev/null 2>&1; then \
		echo "Using makedisc (DreamSDK style)"; \
	else \
		echo "WARNING: Neither mkdcdisc nor makedisc found."; \
		echo "On Windows/DreamSDK use the Shell tools; on Linux install mkdcdisc."; \
	fi

clean:
	@echo "==> Cleaning"
	@find examples -name "*.elf" -o -name "*.bin" -o -name "*.cdi" -o -name "1ST_READ.BIN" | xargs rm -f 2>/dev/null || true

help:
	@echo "dc-sdk Makefile targets:"
	@echo "  make          - build examples"
	@echo "  make cdi      - try to produce a bootable CDI"
	@echo "  make clean    - remove build artefacts"
	@echo ""
	@echo "Remember to source kos/environ.sh (or open DreamSDK Shell) first."
