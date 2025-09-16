# Integration Scripts

This folder contains two FastAPI-based analysis scripts for skills and jobs data from the SKILLAB Tracker API.

## Scripts Overview

- **`turf.py`** - TURF (Total Unduplicated Reach and Frequency) Analysis for skill combinations
- **`HCV.py`** - Hierarchical Cumulative Voting analysis for skill prioritization

## Prerequisites

1. **Environment Setup:**
   ```bash
   # Activate your conda environment
   conda activate bci4rl_env
   
   # Install required packages
   pip install fastapi uvicorn pandas requests openpyxl
   ```

2. **Required Files:** (✅ Already present)
   - `new_ESCO_mapping.xlsx` - ESCO skills taxonomy mapping

## Running TURF Analysis

### 1. Start the Server
```bash
cd integration
uvicorn turf:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Access the API
**Required Parameters:**
- `pillar`: `"skills"`, `"knowledge"`, or `"traversal"`
- `occupation`: ESCO occupation code (e.g., `"C2511"`)
- `source`: (optional) Data source filter

**Examples:**
```bash
# Browser
http://localhost:8000/TurfAnalysis?pillar=skills&occupation=C2511

# curl
curl "http://localhost:8000/TurfAnalysis?pillar=skills&occupation=C2511"

# With source filter
curl "http://localhost:8000/TurfAnalysis?pillar=skills&occupation=C2511&source=linkedin"
```

## Running HCV Analysis

### 1. Start the Server
```bash
cd integration
uvicorn HCV:app --host 0.0.0.0 --port 8001 --reload
```

### 2. Access the API
**Required Parameters:**
- `url`: SKILLAB API endpoint
- `pillar`: `"skills"`, `"knowledge"`, or `"traversal"`
- `occupation`: ESCO occupation code
- `source`: (optional) Data source filter

**Example:**
```bash
curl "http://localhost:8001/HierarchicalCumulativeVoting?url=http://skillab-tracker.csd.auth.gr/api/jobs&pillar=skills&occupation=C2511"
```

## Common ESCO Occupation Codes

- `C2511` - Systems analysts
- `C2512` - Software developers  
- `C2513` - Web and multimedia developers
- `C2514` - Applications programmers

## Output

- **TURF**: Returns skill combinations ranked by reach (job coverage) and frequency
- **HCV**: Returns skills ranked by hierarchical importance with priorities
- Results are cached in `Completed_Analyses/` folder

## Notes

- Both scripts connect to SKILLAB Tracker API with embedded credentials
- Results are automatically cached to avoid re-computation
- Use different ports (8000, 8001) to run both scripts simultaneously
