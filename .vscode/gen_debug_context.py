#!/usr/bin/env python3
"""
gen_debug_context.py - Auto-generates the debug context from the Makefile.

Asks the Makefile (``make -s print-vars``) for the resolved COMPILE_DIR, BOARD
and ZEPHYR_SDK_INSTALL_DIR, then resolves:
  - the GDB executable inside the Zephyr SDK (SDK 1.x and 0.x layouts)
  - the SEGGER J-Link device name for the board (nRF54L15 DK -> nRF54L15_M33)
  - the SoC SVD file shipped with nrfx (for the peripheral viewer)

Writes the results as "zephyr.*" keys into .vscode/settings.json so that
launch.json can reference them via ${config:zephyr.*}.

Run automatically via the "gen-debug-context" VS Code preLaunchTask.
"""

import re
import subprocess
import sys
from pathlib import Path

_BLOCK_START = '    // ─── Zephyr debug context (auto-generated — do not edit manually) ─────'
_BLOCK_END   = '    // ─────────────────────────────────────────────────────────────────────────'

# board prefix -> (J-Link device, SVD file name in nrfx/bsp/stable/mdk)
_JLINK_TARGETS = {
    'nrf54l15dk': ('nRF54L15_M33', 'nrf54l15_application.svd'),
    'nrf52840dk': ('nRF52840_xxAA', 'nrf52840.svd'),
    'nrf5340dk':  ('nRF5340_xxAA_APP', 'nrf5340_application.svd'),
}


def _board_to_gdb_arch(board: str) -> str:
    return 'riscv64-zephyr-elf' if 'riscv' in board.lower() else 'arm-zephyr-eabi'


def _make_vars(ws: Path) -> dict:
    out = subprocess.run(['make', '-s', '--no-print-directory', 'print-vars'],
                         cwd=ws, capture_output=True, text=True, check=True).stdout
    return dict(line.split('=', 1) for line in out.splitlines() if '=' in line)


def _find_gdb(sdk_dir: Path, arch: str) -> str:
    for cand in (sdk_dir / 'gnu' / arch / 'bin' / f'{arch}-gdb',   # Zephyr SDK 1.x
                 sdk_dir / arch / 'bin' / f'{arch}-gdb'):          # Zephyr SDK 0.x
        if cand.exists():
            return str(cand)
    return 'gdb-multiarch'


def _find_svd(ws: Path, name: str) -> str:
    mdk = ws / 'modules' / 'hal' / 'nordic' / 'nrfx' / 'bsp' / 'stable' / 'mdk'
    hits = sorted(mdk.glob(name)) if mdk.exists() else []
    return str(hits[0].relative_to(ws)) if hits else ''


def _update_settings(settings_path: Path, values: dict):
    content = settings_path.read_text(encoding='utf-8')

    lines = [f'    "{k}": "{v}"' for k, v in values.items()]
    new_block = f'{_BLOCK_START}\n' + ',\n'.join(lines) + f',\n{_BLOCK_END}'

    if _BLOCK_START in content:
        pattern = re.escape(_BLOCK_START) + r'.*?' + re.escape(_BLOCK_END)
        content = re.sub(pattern, lambda _m: new_block, content, flags=re.DOTALL)
    else:
        last_brace = content.rfind('}')
        before = content[:last_brace].rstrip()
        if before and not before.endswith(','):
            before += ','
        content = before + '\n\n' + new_block + '\n}\n'

    settings_path.write_text(content, encoding='utf-8')


def main():
    ws = Path(__file__).resolve().parent.parent

    try:
        mk = _make_vars(ws)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f'ERROR: could not query the Makefile: {exc}', file=sys.stderr)
        sys.exit(1)

    compile_dir = mk['COMPILE_DIR']
    board = mk['BOARD']
    build_dir = mk.get('BUILD_DIR', f'{compile_dir}/build')
    sdk_dir = Path(mk.get('ZEPHYR_SDK_INSTALL_DIR', ''))
    # NCS builds with sysbuild: the application image lives in
    # <build>/<app dir name>/; without sysbuild it is <build>/ directly.
    app_build = f'{build_dir}/{Path(compile_dir).name}'
    if (ws / build_dir / 'zephyr' / 'zephyr.elf').exists() and \
            not (ws / app_build).exists():
        app_build = build_dir

    arch = _board_to_gdb_arch(board)
    gdb = _find_gdb(sdk_dir, arch)
    jlink_device, svd_name = _JLINK_TARGETS.get(board.split('/')[0], ('', ''))
    svd = _find_svd(ws, svd_name) if svd_name else ''

    print('[gen_debug_context]')
    print(f'  COMPILE_DIR  : {compile_dir}')
    print(f'  BOARD        : {board}')
    print(f'  GDB          : {gdb}')
    print(f'  J-Link device: {jlink_device or "(none - board is not debuggable via J-Link)"}')
    print(f'  SVD file     : {svd or "(none)"}')
    if not jlink_device:
        print('  WARNING: the VS Code debug config only supports the nRF54L15 DK (J-Link).')

    _update_settings(ws / '.vscode' / 'settings.json', {
        'zephyr.compileDir':  compile_dir,
        'zephyr.appBuildDir': app_build,
        'zephyr.board':       board,
        'zephyr.gdbPath':     gdb,
        'zephyr.jlinkDevice': jlink_device,
        'zephyr.svdFile':     svd,
        'C_Cpp.default.compileCommands':
            f'${{workspaceFolder}}/{app_build}/compile_commands.json',
    })
    print('  settings.json updated  ✓')


if __name__ == '__main__':
    main()
