#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../stage-1-simulation"
if [[ ! -x node_modules/.bin/vite ]]; then ./setup.sh; fi
exec ./node_modules/.bin/vite --host 127.0.0.1 --strictPort --port 4186 --open /level-3/ "$@"
