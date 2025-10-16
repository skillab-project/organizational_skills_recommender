from typing import Union

from fastapi import FastAPI

from external_queries import api_get_jobs
from analysis import recommend_jobs, preprocess_data

app = FastAPI()


@app.get("/get_recommendations/{item_id}")
def get_jobs_recommendations(item_id: int, options: Union[str, None] = None):
    #Here runs your code


    result = api_get_jobs(
            page=1,
            page_size=100,
            keywords=["python", "java"],
            keywords_logic="and",
            skill_ids_logic="or",
            occupation_ids_logic="or",
        )
    print("result: ", result.keys())
    
    df = preprocess_data(result)
    # df = recommend_jobs(result)
    # with open("result.json", "w") as f:
    #     import json

    #     json.dump(result, f, indent=4)      
    # return {"count" : result['count'], "data" : df.head()}



if __name__ == "__main__":
    #if you want to run it locally without docker
    data = get_jobs_recommendations(1)

    #otherwise:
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