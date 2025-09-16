#!/bin/bash

# Quick TURF Analysis Script
# Usage: ./quick_turf.sh [pillar] [occupation] [source]

PILLAR=${1:-"skills"}
OCCUPATION=${2:-"C2511"} 
SOURCE=$3

cd "$(dirname "$0")"

# Start server in background
uvicorn turf:app --host 0.0.0.0 --port 8000 > /dev/null 2>&1 &
SERVER_PID=$!

# Wait for server to start
sleep 5

# Build URL
URL="http://localhost:8000/TurfAnalysis?pillar=$PILLAR&occupation=$OCCUPATION"
if [ -n "$SOURCE" ]; then
    URL="$URL&source=$SOURCE"
fi

echo "Running TURF analysis..."
echo "URL: $URL"

# Make API call
curl -s "$URL" | jq '.'

# Stop server
kill $SERVER_PID 2>/dev/null
