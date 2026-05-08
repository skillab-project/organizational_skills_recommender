from typing import Union

from fastapi import FastAPI

from external_queries import api_get_jobs
from analysis import recommend_jobs

app = FastAPI()


@app.get("/get_recommendations/{item_id}")
def get_recommendations(item_id: int, options: Union[str, None] = None):
    #Here runs your code


    result = api_get_jobs(
            page=1,
            page_size=100,
            keywords=["python", "java"],
            keywords_logic="and",
            skill_ids_logic="or",
            occupation_ids_logic="or",
        )

    df = recommend_jobs(result)
    # with open("result.json", "w") as f:
    #     import json

    #     json.dump(result, f, indent=4)      

    return {"count" : result['count']}


if __name__ == "__main__":
    #if you want to run it locally without docker
    data = get_recommendations(1)

    #otherwise:
    #uvicorn main:app --host 0.0.0.0 --port 8012

