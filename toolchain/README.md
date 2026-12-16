# toolchain/

This directory holds notes and helper scripts for obtaining a working SH-4 cross-compiler + KallistiOS.

## Option A – Windows (recommended for most users)

1. Download **DreamSDK R4 (4.0.11.2508)** from  
   https://github.com/dreamsdk/dreamsdk/releases
2. Run the installer, keep the default path `C:\DreamSDK`.
3. Open **DreamSDK Manager** and confirm the toolchain + KOS are installed.
4. Open **DreamSDK Shell** for all subsequent commands.

KallistiOS is compiled during installation. kos-ports are **not** – install any you need afterwards.

## Option B – Linux / macOS (manual)

```bash
sudo mkdir -p /opt/toolchains/dc
sudo chown -R $(id -u):$(id -g) /opt/toolchains/dc

git clone https://github.com/KallistiOS/KallistiOS.git /opt/toolchains/dc/kos
# (or use the kos/ submodule that setup.sh already cloned)

# Install build prerequisites for your distro (or brew on macOS)
cd /opt/toolchains/dc/kos/utils/dc-chain   # older checkouts may say kos-chain
# Follow the README inside dc-chain – the build can take several hours

cp /opt/toolchains/dc/kos/doc/environ.sh.sample /opt/toolchains/dc/kos/environ.sh
# edit environ.sh if needed, then:
source /opt/toolchains/dc/kos/environ.sh
cd /opt/toolchains/dc/kos && make
```

## Verification

After the environment is active you should have:

- `kos-cc` / `kos-c++`
- `scramble`
- `makeip` (or equivalent)
- `mkdcdisc` (Linux) or the DreamSDK disc tools

Test with the classic example:

```bash
cd $KOS_BASE/examples/dreamcast/2ndmix
make
```
