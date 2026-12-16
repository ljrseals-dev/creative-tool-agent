# examples/

Place Dreamcast sample projects here.

A minimal “hello” skeleton will be added later.  
Until then you can copy any example from `kos/examples/dreamcast/` after the KOS submodule is initialised.

Typical workflow:

```bash
source ../kos/environ.sh          # or open DreamSDK Shell
cd hello
make
make cdi                          # if mkdcdisc / DreamSDK tools are present
```

Test the resulting `.cdi` / `.elf` in Flycast or Redream.
