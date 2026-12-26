#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mode=netns
if [[ ${1:-} == sim || ${1:-} == netns ]]; then
    mode=$1
    shift
fi
case ${1:-all} in
    all) scenarios=baseline,loss5,asym,churn ;;
    loss) scenarios=loss5 ;;
    delay) scenarios=asym ;;
    baseline|churn|asym|loss5) scenarios=$1 ;;
    *) echo "Usage: $0 [netns|sim] [all|baseline|loss|delay|churn]" >&2; exit 2 ;;
esac
exec python3 run_experiments.py --mode "$mode" --scenarios "$scenarios" \
    --reps "${REPS:-5}" --seed-base "${SEED_BASE:-41}" --analyze
