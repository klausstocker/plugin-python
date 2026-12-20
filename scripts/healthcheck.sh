#!/bin/bash
set -eu
test "$(curl --fail --silent --show-error --max-time 5 http://127.0.0.1:8080/ping)" = pong
