#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m collect.quotes
python3 build.py
