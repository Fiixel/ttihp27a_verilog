#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
out=test/sim_build/coverage
mkdir -p "$out"
args=(--cc --coverage --coverage-expr --prefix Vpio --Mdir "$out" -Isrc --top-module tt_um_fixel_tinypio src/*.v)
if command -v verilator >/dev/null; then
    verilator "${args[@]}"
    echo "$(verilator --getenv VERILATOR_ROOT)/include" > "$out/includes"
else
    # Nix headers retain read-only permissions after copying.
    if [[ -d "$out/include" ]]; then chmod -R u+w "$out/include"; fi
    docker run --rm --network none --user "$(id -u):$(id -g)" \
        -v "$PWD/src:/work/src:ro" -v "$PWD/$out:/work/$out" -w /work \
        --entrypoint sh "ghcr.io/librelane/librelane:${LIBRELANE_TAG:-3.1.0.dev8}" \
        -ec 'verilator "$@"
             python3 -c "import shutil,sys; shutil.copytree(sys.argv[1], sys.argv[2], dirs_exist_ok=True)" "$(verilator --getenv VERILATOR_ROOT)/include" test/sim_build/coverage/include' sh "${args[@]}"
    echo "$out/include" > "$out/includes"
fi
