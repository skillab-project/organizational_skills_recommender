import argparse
from typing import Union

from fastapi import FastAPI

from external_queries import api_get_jobs
from skills_analysis import preprocess_data as preprocess_skills_data
from jobs_analysis import preprocess_data as preprocess_jobs_data

app = FastAPI()


@app.get("/get_recommendations/{item_id}")
def get_jobs_recommendations(item_id: int, options: Union[str, None] = None, analysis_type: str = "skills", load_files: bool = True):
    """
    Get job recommendations with analysis.
    
    Args:
        item_id: Item identifier
        options: Additional options
        analysis_type: Type of analysis to run - either "skills" or "jobs" (default: "skills")
        load_files: Whether to load existing CSV files (True) or regenerate them (False) (default: True)
    """
    result = api_get_jobs(
            page=1,
            page_size=97,
            keywords=["python", "java"],
            keywords_logic="and",
            skill_ids_logic="or",
            occupation_ids_logic="or",
        )
    print("result: ", result.keys())
    
    # Choose preprocessing function based on analysis_type
    if analysis_type == "jobs":
        analysis_results = preprocess_jobs_data(result, load_files=load_files)
        print("Using jobs analysis")
    elif analysis_type == "skills":
        analysis_results = preprocess_skills_data(result, load_files=load_files)
        print("Using skills analysis")
    else:
        raise ValueError(f"Invalid analysis type: {analysis_type}. Must be 'skills' or 'jobs'.")
    
    # Extract summary from results (both return dicts with my_company_data and competition_data)
    response_data = {
        "my_company_shape": analysis_results['my_company_data'].shape,
        "competition_shape": analysis_results['competition_data'].shape,
        "my_company_sample": analysis_results['my_company_data'].head().to_dict()
    }
    
    # Add comparison data if available (skills analysis includes it)
    if 'comparison' in analysis_results:
        response_data['comparison_summary'] = {
            key: df.head().to_dict() if not df.empty else "No data"
            for key, df in analysis_results['comparison'].items()
        }
    
    return {"count": result['count'], "analysis_results": response_data}


if __name__ == "__main__":
    # Parse command-line arguments
    parser = argparse.ArgumentParser(description="Get job recommendations with analysis")
    parser.add_argument("--item_id", type=int, default=1, help="Item identifier (default: 1)")
    parser.add_argument("--options", type=str, default=None, help="Additional options (optional)")
    parser.add_argument("--analysis_type", type=str, default="skills", 
                        choices=["skills", "jobs"],
                        help="Type of analysis to run - 'skills' or 'jobs' (default: skills)")
    parser.add_argument("--load_files", action="store_true", default=True,
                        help="Load existing CSV files instead of regenerating (default: True)")
    parser.add_argument("--no-load_files", dest="load_files", action="store_false",
                        help="Regenerate CSV files instead of loading existing ones")
    
    args = parser.parse_args()
    
    # Run locally with parsed arguments
    results_dic = get_jobs_recommendations(args.item_id, args.options, args.analysis_type, args.load_files)

    # Otherwise, to run with uvicorn:
    # uvicorn main:app --host 0.0.0.0 --port 8012



# Run FastAPI and open in browser:
# Start the FastAPI server:
# Open in browser:
# Main app: http://localhost:8012
# Interactive API docs (Swagger UI): http://localhost:8012/docs
# Alternative docs (ReDoc): http://localhost:8012/redoc
# For your specific endpoint:
# Based on your main.py, access:
# t:8012/get_recommendations/1
# http://localhost:8012/get_recommendations/1


# Using Swagger UI (/docs):
# Find your endpoint - You'll see /get_recommendations/{item_id} listed
# Click on it to expand
# Click "Try it out" button
# Fill in parameters:
# item_id: enter a number (e.g., 1)
# options: enter a string or leave empty (optional)
# Click "Execute" button
# View response below - you'll see:
# Response body (JSON)
# Response code
# Response headers