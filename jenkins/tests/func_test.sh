#!/bin/bash

# ****************************
# *** Run Functional tests ***
# ****************************

HOST_URL=${1:-"localhost:8012"}

echo "*** Testing Organizational Skills Recommender ***"

# *** Test #1: Check if Docker container is running
CONTAINER_NAME="organizational-skills-recommender"
if ! docker ps | grep -q $CONTAINER_NAME; then
    echo "*** ERROR: Container $CONTAINER_NAME is not running"
    exit 1
fi
echo "✅ Container is running"

# *** Test #2: Health endpoint
echo "*** Testing Health endpoint ***"
responseCode=$(curl -s -o /dev/null -w "%{http_code}" "http://${HOST_URL}/health")
if [[ ${responseCode} == 200 ]]; then
    echo "✅ Health endpoint returned 200"
else
    echo "❌ Health endpoint returned $responseCode"
    exit 1
fi

# *** Test #3: Test app module imports
echo "*** Testing app module imports ***"
docker exec $CONTAINER_NAME python -c "
from app import tracker_client, task_manager, gap_analysis_service
from app.schemas import AnalysisStartIn, TaskResponse
print('✅ All app module imports OK')
"
if [ $? -ne 0 ]; then
    echo "❌ App module import tests failed"
    exit 1
fi

# *** Test #4: Test analysis module imports
echo "*** Testing analysis module imports ***"
docker exec $CONTAINER_NAME python -c "
import sys
sys.path.append('/organizational_skills_recommender/organizational_skills_recommender')

from main_skills_gap_analysis import MainSkillsGapAnalysis
print('✅ MainSkillsGapAnalysis imported')

from main_jobs_gap_analysis import MainJobsGapAnalysis
print('✅ MainJobsGapAnalysis imported')

import pandas as pd
import matplotlib.pyplot as plt
import plotly.graph_objects as go
print('✅ Data science libraries imported')
"
if [ $? -ne 0 ]; then
    echo "❌ Analysis module tests failed"
    exit 1
fi

# *** Test #5: OpenAPI docs endpoint
echo "*** Testing OpenAPI docs ***"
responseCode=$(curl -s -o /dev/null -w "%{http_code}" "http://${HOST_URL}/docs")
if [[ ${responseCode} == 200 ]]; then
    echo "✅ OpenAPI docs accessible"
else
    echo "⚠️  OpenAPI docs returned $responseCode"
fi

echo "*** Functional tests completed successfully ***"