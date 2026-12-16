# zero/ – Placeholder

The original request listed `ljrseals-dev/zero` as an input.

**Verified fact:**  
The public repository https://github.com/ljrseals-dev/Zero is a pure x86-64 NASM bare-metal kernel that boots a 2.5B LLM. It has **no** relation to the Sega Dreamcast, KallistiOS, or SH-4.

Therefore this directory is left as a placeholder.

### What you should do

1. If you have a private or different repository that is meant to be the Dreamcast “zero” component (kernel, language runtime, or engine layer), replace the contents of this directory or add it as a proper git submodule.
2. Update `.gitmodules` with the correct URL.
3. Decide whether `zero` **replaces** KOS or **builds on top of** KOS. That decision changes the top-level Makefile and the setup script.

Until then, the rest of the SDK (KOS + engine + docs) is fully usable.
