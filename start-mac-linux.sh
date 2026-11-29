#!/usr/bin/env bash
cd "$(dirname "$0")"
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
[ -f .env ] || cp .env.example .env
set -a; source .env; set +a
uvicorn app.main:app --reload
