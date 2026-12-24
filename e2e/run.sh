#!/bin/sh
# Browser-flow test with a scripted model. Usage: sh e2e/run.sh   (needs: pip deps, node 20+, npm i jsdom in e2e/)
export DB=$(mktemp -u) SESSION_DB=$(mktemp -u) TWIGGY_CLOCK=13:00 GEMINI_API_KEY=x GEMINI_BASE=http://127.0.0.1:9100
python server.py >/dev/null 2>&1 & S=$!; python e2e/fake_gemini.py & G=$!; PORT=3001 python genie.py >/dev/null 2>&1 & W=$!
sleep 4; (cd e2e && node browser_test.js); R=$?; kill $S $G $W; exit $R
