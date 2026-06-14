# OAS Solver Runtime

This directory tracks only the small launcher script. The actual OAS AppImage
and its extracted runtime are external artifacts and are intentionally ignored.

Expected external file:

- `OAS-2026-01-28_e005e079b1-x86_64.AppImage`

The wrapper `run_oas.sh` exists because direct AppImage launch can fail on
systems without FUSE. When needed, it extracts the AppImage locally and launches
the bundled `usr/bin/OAS` binary through the bundled dynamic loader.

Generated local runtime files are ignored:

- `squashfs-root/`
- `local_libs/`
