#!/bin/bash
# Kurzform für tools/sammlung.py test:  ./test.sh [app] [--engine sek|grundschule] [--e2e] [--webkit] [--shots]
# Browser-Tests brauchen PW_PATH (playwright-Modul) und ggf. CHROME_PATH, z. B. in tests/env.local.sh.
cd "$(dirname "$0")" || exit 1
[ -f tests/env.local.sh ] && . tests/env.local.sh
export PW_PATH=${PW_PATH:-playwright}
[ -f engines/sek/build.py ] && [ -f engines/grundschule/build.py ] && [ -d apps/grundschule/apps ] || git submodule update --init
exec python3 tools/sammlung.py test "$@"
