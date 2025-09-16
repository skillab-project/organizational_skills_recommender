#!/bin/bash

# Complete TURF Analysis Shell Script
# This script starts the server and performs analysis

# Configuration
PILLAR=${1:-"skills"}           # Default to "skills" if not provided
OCCUPATION=${2:-"C2511"}        # Default to "C2511" if not provided  
SOURCE=${3:-""}                 # Optional source parameter
PORT=8000
HOST="localhost"

echo "============================================"
echo "TURF Analysis Script"
echo "============================================"
echo "Pillar: $PILLAR"
echo "Occupation: $OCCUPATION"
if [ -n "$SOURCE" ]; then
    echo "Source: $SOURCE"
fi
echo "============================================"

# Navigate to integration directory
cd "$(dirname "$0")"

# Check if new_ESCO_mapping.xlsx exists
if [ ! -f "new_ESCO_mapping.xlsx" ]; then
    echo "Error: new_ESCO_mapping.xlsx not found in current directory"
    exit 1
fi

# Function to check if server is running
check_server() {
    curl -s "http://$HOST:$PORT" > /dev/null 2>&1
    return $?
}

# Function to start server in background
start_server() {
    echo "Starting TURF server in background..."
    uvicorn turf:app --host 0.0.0.0 --port $PORT > server.log 2>&1 &
    SERVER_PID=$!
    echo "Server PID: $SERVER_PID"
    
    # Wait for server to start
    echo "Waiting for server to start..."
    for i in {1..30}; do
        if check_server; then
            echo "Server is ready!"
            return 0
        fi
        sleep 1
        echo -n "."
    done
    
    echo "Error: Server failed to start within 30 seconds"
    kill $SERVER_PID 2>/dev/null
    exit 1
}

# Function to make API call
make_api_call() {
    local url="http://$HOST:$PORT/TurfAnalysis?pillar=$PILLAR&occupation=$OCCUPATION"
    
    if [ -n "$SOURCE" ]; then
        url="$url&source=$SOURCE"
    fi
    
    echo "Making API call to: $url"
    echo "============================================"
    
    # Make the API call and save response
    local output_file="turf_results_${OCCUPATION}_${PILLAR}"
    if [ -n "$SOURCE" ]; then
        output_file="${output_file}_${SOURCE}"
    fi
    output_file="${output_file}.json"
    
    curl -s "$url" | jq '.' > "$output_file"
    
    if [ $? -eq 0 ]; then
        echo "Results saved to: $output_file"
        echo "Analysis completed successfully!"
    else
        echo "Error: API call failed"
        return 1
    fi
}

# Function to cleanup
cleanup() {
    echo "Cleaning up..."
    if [ -n "$SERVER_PID" ]; then
        echo "Stopping server (PID: $SERVER_PID)..."
        kill $SERVER_PID 2>/dev/null
        wait $SERVER_PID 2>/dev/null
    fi
    echo "Cleanup completed."
}

# Set trap for cleanup on script exit
trap cleanup EXIT

# Main execution
if ! check_server; then
    start_server
    SERVER_STARTED=1
else
    echo "Server is already running"
    SERVER_STARTED=0
fi

# Make the API call
make_api_call

# If we started the server, keep it running for additional calls
if [ $SERVER_STARTED -eq 1 ]; then
    echo ""
    echo "============================================"
    echo "Server is still running for additional calls:"
    echo "http://$HOST:$PORT/TurfAnalysis?pillar=PILLAR&occupation=OCCUPATION"
    echo ""
    echo "Press Ctrl+C to stop the server and exit"
    echo "============================================"
    
    # Wait for user interrupt
    wait $SERVER_PID
fi
