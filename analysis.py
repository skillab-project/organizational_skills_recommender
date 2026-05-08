import pandas as pd
import json

def recommend_jobs(result):
    df = pd.DataFrame(result["items"])

    # Show first rows
    print(df.head())

    # Optional: flatten lists (skills, occupations) to comma-separated strings for easier viewing
    df["skills"] = df["skills"].apply(lambda x: ", ".join(x))
    df["occupations"] = df["occupations"].apply(lambda x: ", ".join(x))
    print(df[["id", "title", "location", "skills"]].head())
    return df