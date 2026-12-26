#!/usr/bin/env bash
# Phase 1: automated Baseline local scenario (1 server + 4 clients on localhost).
cd "$(dirname "$0")" && python3 run_baseline.py
