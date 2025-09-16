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

def api_extract(url,occupation,source):
    url = url
    headers = {
        'accept': 'application/json',
        'Content-Type': 'application/x-www-form-urlencoded'
    }
    data = {
        'occupation_ids': occupation,
        'sources': source
    }

    response = requests.post(url, headers=headers, data=data)

    return response.json()

def create_skills_list(source_data):
    skill_list = []
    for item in source_data.get("items", []):
        skill_list.append(item.get("skills", []))
    return skill_list


def create_children_dictionary(column, skills_df):
# Initialize the dictionary to organize by levels
    from collections import defaultdict

    skills_by_level = defaultdict(dict)


    # Populate the dictionary

    for _, row in skills_df.iterrows():

        skill_id = row['conceptUri']

        skill_levels = row[column]

        children = row['children']

        for level in skill_levels:
            skills_by_level[level][skill_id] = children

    return skills_by_level

def create_ancestors_dict(column, skills_df):
    ancestors_dict = {}
    for index,row in skills_df.iterrows():
        skill_id = row['conceptUri']
        ancestors = row[column]
        all_ancestors = []
        if ancestors:
            for ancestor_list in ancestors:
                for skill in ancestor_list:
                    all_ancestors.append(skill)
            final_ancestors = list(set(all_ancestors))
            ancestors_dict[skill_id] = final_ancestors
    return ancestors_dict

def find_unique_ids(children_dict):
    unique_skill_ids = set()

    for level, skills in children_dict.items():
        for skill_id, children in skills.items():
            unique_skill_ids.add(skill_id)  # Add parent skill ID
            unique_skill_ids.update(children)  # Add child skill IDs

    unique_skill_ids = list(unique_skill_ids)
    return unique_skill_ids

def compute_relative_frequencies(list_of_skills):
    frequency_dict = {}
    for skill_list in list_of_skills:
        for skill in skill_list:
            if skill in frequency_dict.keys():
                frequency_dict[skill] += 1
            else:
                frequency_dict[skill] = 1

    for key, value in frequency_dict.items():
        frequency_dict[key] = value / len(list_of_skills)

    return frequency_dict

def create_final_skill_list(list_of_skills, unique_skill_ids, ancestors_dict):
    new_skills_list = []

    for skill_list in list_of_skills:
        temp_list = []
        for skill in skill_list:
            if skill in unique_skill_ids:
                for ancestor in ancestors_dict[skill]:
                    temp_list.append(ancestor)
                temp_list.append(skill)
        new_skills_list.append(temp_list)

    filtered_skills = [skill_list for skill_list in new_skills_list if skill_list]

    final_skills_list = []
    for skill_list in filtered_skills:
        new_list = set(skill_list)
        new_list = [item for item in new_list]
        final_skills_list.append(new_list)

    return final_skills_list

def filter_skills_hierarchy(children_dict, valid_skill_ids):
    filtered_skills_hierarchy = {}

    for level, ancestors in children_dict.items():
        filtered_level = {}
        for ancestor, children in ancestors.items():
            if ancestor in valid_skill_ids or any(child in valid_skill_ids for child in children):
                filtered_children = [child for child in children if child in valid_skill_ids]
                if ancestor in valid_skill_ids or filtered_children:
                    filtered_level[ancestor] = filtered_children
        filtered_skills_hierarchy[level] = filtered_level

    return filtered_skills_hierarchy


@app.get("/HierarchicalCumulativeVoting")
def hcv(url: str, pillar: str, occupation:str, source: str = None):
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
        skills_df = pd.read_excel('new_ESCO_mapping.xlsx')
        skills_df['skills_levels'] = skills_df['skills_levels'].apply(eval)  # Convert strings to lists
        skills_df['knowledge_levels'] = skills_df['knowledge_levels'].apply(eval)  # Convert strings to lists
        # skills_df['language_levels'] = skills_df['language_levels'].apply(eval)  # Convert strings to lists
        skills_df['traversal_levels'] = skills_df['traversal_levels'].apply(eval)  # Convert strings to lists
        skills_df['skills_ancestors'] = skills_df['skills_ancestors'].apply(eval)  # Convert strings to lists
        skills_df['knowledge_ancestors'] = skills_df['knowledge_ancestors'].apply(eval)  # Convert strings to lists
        # skills_df['language_ancestors'] = skills_df['language_ancestors'].apply(eval)  # Convert strings to lists
        skills_df['traversal_ancestors'] = skills_df['traversal_ancestors'].apply(eval)  # Convert strings to lists
        skills_df['children'] = skills_df['children'].apply(eval)  # Convert strings to lists

        skill_labels_dict = {}
        for index, row in skills_df.iterrows():
            skill_labels_dict[row['conceptUri']] = row['preferredLabel']

        source_data = api_extract(url,occupation,source)
        print('Retrieving ' + str(source_data.get("count")) + ' jobs from the SKILLAB Tracker API')
        number_of_pages = int(math.ceil(source_data.get("count")/300))

        skills_list = []
        for i in range(1,number_of_pages+1):
            print(i)
            url = 'http://skillab-tracker.csd.auth.gr/api/jobs?page={}'.format(i)
            print(url)
            source_data = api_extract(url,occupation,source)
            temp_skills_list = create_skills_list(source_data)
            skills_list = skills_list + temp_skills_list

        print('Retrieved ' + str(source_data.get("count")) + ' jobs from the SKILLAB Tracker API')
        print('Created skills list')
        print('Number of jobs:{}'.format(len(skills_list)))
        time.sleep(2)
        levels_column = '{}_levels'.format(pillar)
        ancestors_column = '{}_ancestors'.format(pillar)

        pillar_children = dict(create_children_dictionary(levels_column, skills_df))
        pillar_ancestors = create_ancestors_dict(ancestors_column, skills_df)

        print('Created children and ancestor dictionaries')

        time.sleep(3)
        print('Applying Hierarchical Cumulative Voting on detected skills')
        time.sleep(2)

        unique_ids = find_unique_ids(pillar_children)

        final_skills_list = create_final_skill_list(skills_list, unique_ids, pillar_ancestors)

        frequency_dict = compute_relative_frequencies(final_skills_list)
        valid_skill_ids = (set(frequency_dict.keys()))
        valid_skill_ids = [id for id in valid_skill_ids]
        filtered_skills_hierarchy = filter_skills_hierarchy(pillar_children, valid_skill_ids)

        ancestors_dict = {}
        HCV_df = pd.DataFrame(
            columns=['skill', 'level', 'ancestor', 'relative frequency', 'ancestor frequency', 'compensation factor',
                     'intermediate priority', 'normalized priority'])

        for level in range(len(filtered_skills_hierarchy)):
            if level == 0:
                intermediate_priorities = []
                for skill in filtered_skills_hierarchy[level]:
                    compensation_factor = len(filtered_skills_hierarchy[level][skill])
                    for child in filtered_skills_hierarchy[level][skill]:
                        intermediate_priority = frequency_dict[child] * frequency_dict[skill]
                        intermediate_priorities.append(intermediate_priority)
                    for child in filtered_skills_hierarchy[level][skill]:
                        intermediate_priority = frequency_dict[child] * frequency_dict[skill]
                        normalized_priority = intermediate_priority / sum(intermediate_priorities)
                        ancestors_dict[child] = normalized_priority
                        HCV_entry = [skill_labels_dict[child], level + 1, skill_labels_dict[skill], frequency_dict[child],
                                     1, compensation_factor, intermediate_priority, normalized_priority]
                        HCV_df.loc[len(HCV_df)] = HCV_entry
            elif level < len(filtered_skills_hierarchy) - 1:
                intermediate_priorities = []
                for skill in filtered_skills_hierarchy[level]:
                    compensation_factor = len(filtered_skills_hierarchy[level][skill])
                    for child in filtered_skills_hierarchy[level][skill]:
                        intermediate_priority = frequency_dict[child] * ancestors_dict[skill] * compensation_factor
                        intermediate_priorities.append(intermediate_priority)
                for skill in filtered_skills_hierarchy[level]:
                    compensation_factor = len(filtered_skills_hierarchy[level][skill])
                    for child in filtered_skills_hierarchy[level][skill]:
                        intermediate_priority = frequency_dict[child] * ancestors_dict[skill] * compensation_factor
                        normalized_priority = intermediate_priority / sum(intermediate_priorities)
                        ancestors_dict[child] = normalized_priority
                        HCV_entry = [skill_labels_dict[child], level + 1, skill_labels_dict[skill], frequency_dict[child],
                                     ancestors_dict[skill], compensation_factor, intermediate_priority, normalized_priority]
                        HCV_df.loc[len(HCV_df)] = HCV_entry

        HCV_df['rank'] = HCV_df.groupby('level')['normalized priority'].rank(method='dense', ascending=False)
        HCV_JSON = HCV_df.to_json(orient='records')
        HCV_JSON = json.loads(HCV_JSON)

        if source:
            with open("Completed_Analyses/completed_analysis_{}_{}_{}.json".format(reg_occupation,pillar,source), "w", encoding="utf-8") as json_file:
                json.dump(HCV_JSON, json_file, indent=4, ensure_ascii=False)
        else:
            with open("Completed_Analyses/completed_analysis_{}_{}.json".format(reg_occupation,pillar), "w", encoding="utf-8") as json_file:
                json.dump(HCV_JSON, json_file, indent=4, ensure_ascii=False)

        print("JSON saved successfully!")

        return HCV_JSON