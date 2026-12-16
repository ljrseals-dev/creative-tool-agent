# dc-sdk

Unified Sega Dreamcast homebrew SDK that combines:

- **KallistiOS (KOS)** – the standard Dreamcast development library / pseudo-OS
- **Toolchain** – DreamSDK R4 (Windows) or dc-chain (Linux/macOS)
- **engine/** – ljrseals-dev/game-engine-files (header-only C++17 “Unrealistic Engine”)
- **docs/** – ljrseals-dev/game-engine-docs + Kochise/dreamcast-docs (bare-metal hardware docs)
- **zero/** – placeholder (see note below)
- **examples/** – sample projects that build with `kos-cc`

## Goals

Supports **both**:
- (a) Building a bootable CDI of the SDK / examples
- (b) A full development environment for writing Dreamcast games

## Quick start (one command)

```bash
# After cloning this repo
./setup.sh
```

The script will:
1. Detect host OS (Windows/DreamSDK, WSL, Linux, macOS)
2. Clone / update the git submodules
3. Source the KOS environment
4. Verify `kos-cc`, `scramble`, `mkdcdisc` (or equivalents) are available
5. Optionally build the classic `2ndmix` example

## Layout

```
dc-sdk/
├── toolchain/     # Notes + helper scripts for DreamSDK / dc-chain
├── kos/           # git submodule → KallistiOS/KallistiOS
├── zero/          # PLACEHOLDER – see ZERO.md
├── engine/        # git submodule → ljrseals-dev/game-engine-files
├── docs/          # git submodules → game-engine-docs + Kochise/dreamcast-docs
├── examples/      # Sample projects
├── setup.sh       # One-command setup
├── Makefile       # Top-level build (uses kos-cc)
├── .gitmodules
└── README.md
```

## Important notes / unverified items

- **zero/**: The public repository https://github.com/ljrseals-dev/Zero is an x86-64 bare-metal NASM + LLM project and is **not** related to Dreamcast. A placeholder directory and `ZERO.md` are provided. Replace the submodule URL when you have the correct Dreamcast-related repository.
- “Freefall-compatible hosts” could not be verified against any known Dreamcast tooling or emulator requirement.
- CDI creation tools differ between DreamSDK (Windows) and native Linux (`mkdcdisc`). The Makefile and setup script attempt to detect the available tools.

## Building an example

```bash
source kos/environ.sh          # or the DreamSDK Shell equivalent
cd examples/hello
make
make cdi                       # if mkdcdisc / equivalent is present
```

Test the resulting `.elf`, `.bin` or `.cdi` in Flycast or Redream.

## License

- KallistiOS: MIT-style (see kos/LICENSE)
- engine/ and docs/: see the respective repositories
- This wrapper: MIT
