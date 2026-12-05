#!/usr/bin/env bash
# Put the shop back to the known good state.
cd "$(dirname "$0")/../.." && exec .venv/bin/python -m oncall.chaos reset
