#!/usr/bin/env bash
# Optional, for test_recent.py only: public TikTok posts collected to December 2026 (CC BY-SA 4.0, 1.7 GB).
set -euo pipefail
cd "$(dirname "$0")"; DIR="${SPENDRIGHT_DATA:-data}"; mkdir -p "$DIR"
curl -fL -o "$DIR/recent.parquet" https://huggingface.co/datasets/ScrapeExchange/tiktok-video-2m-plus/resolve/3829c9be6e3101b33ae0b6bd1cc444224b1258ee/drand-tiktok-video-0.0.1.parquet
echo "89cd2dda6609020f48b2da1cd1b6deeec27e58cfab2bedb65076d598096a8140  $DIR/recent.parquet" | sha256sum -c -
