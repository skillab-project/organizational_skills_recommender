#!/bin/bash

# Script to run TURF analysis server
echo "Starting TURF Analysis Server..."

# Navigate to integration directory
cd "$(dirname "$0")"

# Check if new_ESCO_mapping.xlsx exists
if [ ! -f "new_ESCO_mapping.xlsx" ]; then
    echo "Error: new_ESCO_mapping.xlsx not found in current directory"
    exit 1
fi

# Start the FastAPI server
echo "Server will be available at: http://localhost:8000"
echo "Example usage: http://localhost:8000/TurfAnalysis?pillar=skills&occupation=C2511"
echo ""
echo "Press Ctrl+C to stop the server"

uvicorn turf:app --host 0.0.0.0 --port 8000 --reload
