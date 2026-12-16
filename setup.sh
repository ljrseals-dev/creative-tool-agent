#!/usr/bin/env bash
# dc-sdk one-command setup script
# Supports Windows (DreamSDK / WSL), Linux, and macOS
set -euo pipefail

echo "=============================================="
echo " dc-sdk setup"
echo "=============================================="

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

# --------------------------------------------------
# 1. Detect host
# --------------------------------------------------
OS="$(uname -s 2>/dev/null || echo Unknown)"
echo "Detected OS: $OS"

if [[ -d "/opt/toolchains/dc" ]] || [[ -n "${KOS_BASE:-}" ]]; then
    echo "KOS toolchain directory already present."
elif [[ "$OS" == "Linux" ]] || [[ "$OS" == "Darwin" ]]; then
    echo "Linux/macOS detected – you will need to build dc-chain (can take hours)."
    echo "See toolchain/README.md for the exact steps."
elif [[ "$OS" == MINGW* ]] || [[ "$OS" == MSYS* ]] || [[ "$OS" == CYGWIN* ]]; then
    echo "Windows / MSYS environment detected."
    echo "Recommended: install DreamSDK R4 from"
    echo "  https://github.com/dreamsdk/dreamsdk/releases"
    echo "and open the DreamSDK Shell before running this script again."
else
    echo "Unknown host. Proceeding with submodule clone only."
fi

# --------------------------------------------------
# 2. Initialise / update git submodules
# --------------------------------------------------
echo ""
echo "==> Initialising git submodules..."
if [[ -f .gitmodules ]]; then
    git submodule update --init --recursive || {
        echo "WARNING: git submodule update failed."
        echo "You can clone the repositories manually:"
        echo "  git clone https://github.com/KallistiOS/KallistiOS.git kos"
        echo "  git clone https://github.com/ljrseals-dev/game-engine-files.git engine"
        echo "  mkdir -p docs && git clone https://github.com/ljrseals-dev/game-engine-docs.git docs/game-engine-docs"
        echo "  git clone https://github.com/Kochise/dreamcast-docs.git docs/dreamcast-docs"
    }
else
    echo "No .gitmodules found – skipping."
fi

# --------------------------------------------------
# 3. zero placeholder reminder
# --------------------------------------------------
if [[ ! -f zero/README.md ]] && [[ ! -f ZERO.md ]]; then
    echo "Creating zero placeholder note..."
fi
echo ""
echo "NOTE: zero/ is a placeholder. See ZERO.md."
echo "      Public ljrseals-dev/Zero is an unrelated x86 project."

# --------------------------------------------------
# 4. Environment check
# --------------------------------------------------
echo ""
echo "==> Checking for KOS tools..."

check_tool() {
    if command -v "$1" >/dev/null 2>&1; then
        echo "  [OK] $1"
        return 0
    else
        echo "  [MISSING] $1"
        return 1
    fi
}

MISSING=0
check_tool kos-cc || MISSING=1
check_tool scramble || true          # may be named differently
check_tool mkdcdisc || check_tool makedisc || true

if [[ $MISSING -eq 1 ]]; then
    echo ""
    echo "Some tools are missing. On Windows open the DreamSDK Shell."
    echo "On Linux/macOS source kos/environ.sh after building the toolchain."
fi

# --------------------------------------------------
# 5. Optional example build
# --------------------------------------------------
echo ""
read -r -p "Attempt to build the classic 2ndmix example now? [y/N] " REPLY
if [[ "${REPLY,,}" == "y" ]]; then
    if [[ -d kos/examples/dreamcast/2ndmix ]]; then
        echo "Building 2ndmix..."
        (cd kos/examples/dreamcast/2ndmix && make) || echo "Build failed – check environment."
    else
        echo "2ndmix example not found (submodule not cloned or different KOS layout)."
    fi
fi

echo ""
echo "=============================================="
echo " Setup finished."
echo " Next steps:"
echo "   1. Source the KOS environment (DreamSDK Shell or source kos/environ.sh)"
echo "   2. cd examples && make"
echo "   3. make cdi   (if tools are present)"
echo "=============================================="
