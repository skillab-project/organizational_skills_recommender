#!/bin/bash

# ****************************
# *** Run Functional tests ***
# ****************************

echo "*** Testing Organizational Skills Recommender Analysis Tools ***"

# *** Test #1: Check if Docker container is running
CONTAINER_NAME="organizational-skills-recommender"
if ! docker ps | grep -q $CONTAINER_NAME; then
    echo "*** ERROR: Container $CONTAINER_NAME is not running"
    exit 1
fi
echo "✅ Container is running"

# *** Test #2: Test Python module imports
echo "*** Testing Python module imports ***"
docker exec $CONTAINER_NAME python -c "
import sys
import os
print('Files in base directory:')
for item in os.listdir('.'):
    print(' -', item)
sys.path.append('/organizational_skills_recommender/organizational_skills_recommender')

print('Current directory:', os.getcwd())
print('Files in current directory:')
for item in os.listdir('.'):
    print(' -', item)
try:
    from main_skills_gap_analysis import MainSkillsGapAnalysis
    print('✅ MainSkillsGapAnalysis imported successfully')
except ImportError as e:
    print('❌ Failed to import MainSkillsGapAnalysis:', e)
    exit(1)

try:
    from main_jobs_gap_analysis import MainJobsGapAnalysis
    print('✅ MainJobsGapAnalysis imported successfully')
except ImportError as e:
    print('❌ Failed to import MainJobsGapAnalysis:', e)
    exit(1)

try:
    import pandas as pd
    import matplotlib.pyplot as plt
    import plotly.graph_objects as go
    print('✅ All required data science libraries imported successfully')
except ImportError as e:
    print('❌ Failed to import required libraries:', e)
    exit(1)

try:
    from main_jobs import main as main_jobs
    main_jobs()
    print('✅ main_jobs function executed successfully')
except ImportError as e:
    print('❌ Failed to execute main_jobs function:', e)
    exit(1)

try:
    from main_skills import main as main_skills
    main_skills()
    print('✅ main_skills function executed successfully')
except ImportError as e:
    print('❌ Failed to execute main_skills function:', e)
    exit(1)

"

if [ $? -ne 0 ]; then
    echo "*** Python module tests failed"
    exit 1
fi

# *** Test #3: Test Data directory accessibility
echo "*** Testing Data directory accessibility ***"
docker exec $CONTAINER_NAME test -d /Data
if [ $? -ne 0 ]; then
    echo "*** ERROR: Data directory not accessible in container"
    exit 1
fi
echo "✅ Data directory is accessible"

# *** Test #4: Test if Jupyter can be accessed (if jupyter service is running)
if docker ps | grep -q "organizational-skills-jupyter"; then
    echo "*** Testing Jupyter Lab accessibility ***"
    JUPYTER_URL="localhost:8888"
    responseCode=$(curl -s -o /dev/null -w "%{http_code}" http://${JUPYTER_URL}/lab)
    if [[ ${responseCode} == 200 ]]; then
        echo "✅ Jupyter Lab is accessible at http://${JUPYTER_URL}"
    else
        echo "⚠️  Jupyter Lab may not be fully ready (response code: $responseCode)"
    fi
fi

echo "*** Functional tests completed successfully ***"