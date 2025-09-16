import pandas as pd
import requests
from fastapi import FastAPI
import json
import time
import re
import os
from pathlib import Path
import math

app = FastAPI()

def api_extract(occupation,source, page_argument):
    API = "https://skillab-tracker.csd.auth.gr/api"
    USERNAME = "skillab_staff"
    PASSWORD = "skillroadtrip00"

    def get_token() -> str:
        res = requests.post(f"{API}/login", json={"username": USERNAME, "password": PASSWORD})
        print(f"Login response status: {res.status_code}")
        if res.status_code != 200:
            print(f"Login failed: {res.text}")
        return res.text.replace('"', "")

    token = get_token()
    skills = requests.post(f"{API}/jobs?page=" + str(page_argument), headers={"Authorization": f"Bearer {token}"},
                           data={'occupation_ids': occupation, 'sources': source})
    
    print(f"Jobs API response status: {skills.status_code}")
    if skills.status_code != 200:
        print(f"Jobs API failed: {skills.text}")
    
    return skills.json()

def create_skills_list(source_data):
    skill_list = []
    for item in source_data.get("items", []):
        skill_list.append(item.get("skills", []))
    return skill_list

def create_skills_df(skills_list):
    unique_skills = sorted(set(skill for sublist in skills_list for skill in sublist))
    data = []
    for i, skills in enumerate(skills_list):
        row = ['yes' if skill in skills else 'no' for skill in unique_skills]
        data.append([i] + row)
    df = pd.DataFrame(data, columns=['list_index'] + unique_skills)

    return df




def perform_turf_analysis_subset(df, n_skills, skill_labels_dict):

    n_combination = [2]
    turf_results = []
    from itertools import combinations

    for combination in n_combination:
        skill_columns = df.columns

        # Validate skill columns contain only 'yes' or 'no'
        valid_skill_columns = [col for col in skill_columns if df[col].isin(['yes', 'no']).all()]

        # Validate n_skills
        if n_skills > len(valid_skill_columns):
            raise ValueError(
                f"n_skills ({n_skills}) cannot exceed the number of valid skill columns ({len(valid_skill_columns)}).")

        # Validate n_combination
        if combination < 1 or combination > n_skills:
            raise ValueError(f"n_combination ({combination}) must be between 1 and n_skills ({n_skills}).")

        # Validate non-empty DataFrame
        if df.empty:
            raise ValueError("Input DataFrame is empty or does not contain valid skill columns.")

        # Select the top n_skills
        skill_columns = valid_skill_columns[:n_skills]
        print(f"\nAnalyzing combinations of these skills: {', '.join(skill_columns)}")

        # Remove rows where all skill columns have 'no' values
        all_no_rows = df[skill_columns].eq('no').all(axis=1)
        if all_no_rows.any():
            print(f"\nRemoving {all_no_rows.sum()} row(s) where all skills are 'no':")

            # Print only 'id' and 'url' columns for these rows
            if 'id' in df.columns and 'url' in df.columns:
                print(df.loc[all_no_rows, ['id', 'url']])
            else:
                print("The columns 'id' and/or 'url' are not present in the DataFrame.")

            # Remove these rows
            df = df[~all_no_rows]  # Keep only rows where not all skills are 'no'

        # Generate all possible combinations of n_combination
        skill_combinations = list(combinations(skill_columns, combination))

    # Store results


        total_cases = len(df)

        for combo in skill_combinations:
            # Calculate reach
            reach_mask = df[list(combo)].eq('yes').any(axis=1)
            reach = reach_mask.sum()
            reach_percentage = (reach / total_cases) * 100

            # Calculate frequency
            jobs_with_skills = df[reach_mask]
            if len(jobs_with_skills) > 0:
                # Count of 'yes' responses for the skills in the combination
                yes_count = jobs_with_skills[list(combo)].eq('yes').sum().sum()
                frequency_count = yes_count
                frequency = yes_count / reach if reach > 0 else 0
            else:
                frequency_count = 0
                frequency = 0
            combo_list = list(combo)
            print(combo_list)
            turf_results.append({
                'Combination': ' + '.join([skill_labels_dict[combo_list[0]], skill_labels_dict[combo_list[1]]]),
                'Reach': reach,
                'Reach %': round(reach_percentage, 2),
                'Frequency': frequency_count,
                'Frequency Ratio': round(frequency, 2),
                'Combination Number': combination
            })

    # Convert to DataFrame and sort by Reach ascending, then Frequency ascending
    results_df = pd.DataFrame(turf_results)
    results_df = results_df.sort_values(['Reach', 'Frequency'], ascending=[False, False])
    TURF_JSON = results_df.to_json(orient='records')
    TURF_JSON = json.loads(TURF_JSON)

    return TURF_JSON


@app.get("/TurfAnalysis")
def turf(pillar: str, occupation:str, source: str = None):

    print("Pillar = ", pillar, "Occupation = ", occupation, "Source = ", source)
    folder = Path("Completed_Analyses")

    if not folder.exists():
        folder.mkdir(parents=True)
        print(f"Folder '{folder}' created.")
    else:
        print(f"Folder '{folder}' already exists, moving on.")

    match = re.search(r'C\d+$', occupation)
    reg_occupation = match.group(0)
    if source:
        file_path = os.path.join(folder, "completed_analysis_{}_{}_{}.json".format(reg_occupation,pillar,source))
    else:
        file_path = os.path.join(folder, "completed_analysis_{}_{}.json".format(reg_occupation, pillar))
    if os.path.exists(file_path):
        print("File exists.")
        with open(file_path, "r", encoding="utf-8") as file:
            file_contents = file.read()  # Read the file
            file_contents = json.loads(file_contents)
            return file_contents

    else:
        skills_mapping = pd.read_excel('new_ESCO_mapping.xlsx')
        skills_mapping['skills_levels'] = skills_mapping['skills_levels'].apply(eval)  # Convert strings to lists
        skills_mapping['knowledge_levels'] = skills_mapping['knowledge_levels'].apply(eval)  # Convert strings to lists
        # skills_df['language_levels'] = skills_df['language_levels'].apply(eval)  # Convert strings to lists
        skills_mapping['traversal_levels'] = skills_mapping['traversal_levels'].apply(eval)  # Convert strings to lists
        skills_mapping['skills_ancestors'] = skills_mapping['skills_ancestors'].apply(eval)  # Convert strings to lists
        skills_mapping['knowledge_ancestors'] = skills_mapping['knowledge_ancestors'].apply(eval)  # Convert strings to lists
        # skills_df['language_ancestors'] = skills_df['language_ancestors'].apply(eval)  # Convert strings to lists
        skills_mapping['traversal_ancestors'] = skills_mapping['traversal_ancestors'].apply(eval)  # Convert strings to lists
        skills_mapping['children'] = skills_mapping['children'].apply(eval)  # Convert strings to lists

        skill_labels_dict = {}
        for index, row in skills_mapping.iterrows():
            skill_labels_dict[row['conceptUri']] = row['preferredLabel']

        source_data = api_extract(occupation,source,1)
        print('Retrieving ' + str(source_data.get("count")) + ' records from the SKILLAB Tracker API')
        number_of_pages = int(math.ceil(source_data.get("count")/300))

        skills_list = []
        for i in range(1,number_of_pages+1):
            print(i)
            source_data = api_extract(occupation,source,i)
            temp_skills_list = create_skills_list(source_data)
            skills_list = skills_list + temp_skills_list

        print('Retrieved ' + str(source_data.get("count")) + ' records from the SKILLAB Tracker API')
        print('Created skills list')
        print('Number of jobs:{}'.format(len(skills_list)))
        
        # Check if we have any data
        if len(skills_list) == 0 or all(len(job_skills) == 0 for job_skills in skills_list):
            return {"error": "No job data or skills found", "message": "Check occupation code and API credentials"}
        
        time.sleep(2)
        skills_df = create_skills_df(skills_list)
        unique_skills = sorted(set(skill for sublist in skills_list for skill in sublist))
        
        if len(unique_skills) == 0:
            return {"error": "No unique skills found", "message": "All jobs have empty skill lists"}
        
        TURF_JSON = perform_turf_analysis_subset(skills_df, len(unique_skills), skill_labels_dict)


        if source:
            with open("Completed_Analyses/completed_analysis_{}_{}_{}.json".format(reg_occupation, pillar, source), "w",
                      encoding="utf-8") as json_file:
                json.dump(TURF_JSON, json_file, indent=4, ensure_ascii=False)
        else:
            with open("Completed_Analyses/completed_analysis_{}_{}.json".format(reg_occupation, pillar), "w",
                      encoding="utf-8") as json_file:
                json.dump(TURF_JSON, json_file, indent=4, ensure_ascii=False)

        print("JSON saved successfully!")

        return TURF_JSON