#!/usr/bin/env bash
# Downloads the public dataset (CC BY-NC 4.0, about 285 MB) and checks it is the version we used.
set -euo pipefail
cd "$(dirname "$0")"; DIR="${SPENDRIGHT_DATA:-data}"; mkdir -p "$DIR"; B=https://huggingface.co/datasets/lingbow/tiktok-video-engagement-1m/resolve/main
for f in videos creator_daily engagement_daily; do [ -s "$DIR/$f.parquet" ] || curl -fL -o "$DIR/$f.parquet" "$B/$f.parquet"; done
(cd "$DIR" && sha256sum -c - <<'S'
fa9c1d63cad6f97aa3c78643ad19e4e159f218892f20fc854aaf0ee64f892c77  creator_daily.parquet
a89e95d2f5e9a4efb9a8de042562d381813e64a2d2d58360f32f2c0856e688af  engagement_daily.parquet
f9011f772ffcd13698eb78b059964d530b16f91727436c3db0bb0d304b2655a1  videos.parquet
S
)
