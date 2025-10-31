import pandas as pd
import numpy as np
import os
import glob
from typing import Tuple, Dict, List, Optional, Union
from sklearn.preprocessing import Normalizer
import warnings
import json
import os
import math
import sys
import logging
from sklearn.preprocessing import MultiLabelBinarizer
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.graph_objects as go
import plotly.express as px

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),  # Console output
        logging.FileHandler('integration_jobs_analysis.log')  # File output
    ]
)
logger = logging.getLogger(__name__)


def preprocess_data(source_data, llm_output_file="occupation_sector_llm.csv", save=False, my_company_rows=20, load_files=True, create_visualizations=True, n_skills=20):
    """
    Process job data and generate recommendations using LLM classification.
    
    Args:
        source_data (dict): Job data from SKILLAB Tracker API
        llm_output_file (str): Output filename for LLM classification results
        save (bool): Whether to save results to Excel file
        my_company_rows (int): Number of rows to assign to "my_company" dataset (default: 20)
        load_files (bool): Whether to load existing files or regenerate (default: True)
        create_visualizations (bool): Whether to create visualizations (default: True)
        n_skills (int): Number of top skills to compare and visualize (default: 20)
        
    Returns:
        pd.DataFrame: DataFrame containing processed job data (without skills column)
        
    Note:
        This function is currently under development. The return type will be changed to
        a dict containing 'comparison', 'my_company_data', 'competition_data' once
        the full processing pipeline is implemented.
    """
    try:
        # Set up output directory
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        output_dir = os.path.join(base_dir, "Data", "integration")
        os.makedirs(output_dir, exist_ok=True)
        logger.info(f"Output directory: {output_dir}")
        temp_skills_data = os.path.join(output_dir, "raw_skills_data.csv")

        # Load skills mapping
        occupations_labels_dict = create_occupations_level_dict()
        logger.debug(f"Loaded {len(occupations_labels_dict)} skill labels")
        # Show first 5 skill labels as a sample
        sample_occupations = dict(list(occupations_labels_dict.items())[:5])
        logger.info(f"Sample occupations labels: {sample_occupations}")

        # Process source data
        record_count = source_data.get("count", 0)
        logger.info(f'Retrieving {record_count} records from the SKILLAB Tracker API')
        number_of_pages = int(math.ceil(record_count / 300))
        logger.debug(f"Number of pages: {number_of_pages}")

        # Create DataFrame and save raw data
        df = pd.DataFrame(source_data["items"])
        logger.info(f"Created DataFrame with {len(df)} rows")
        logger.debug(f"DataFrame columns: {list(df.columns)}")
        logger.info(f"DataFrame head:\n{df.head()}")
        logger.info(f"DataFrame columns: {list(df.columns)}")
        """DataFrame columns: ['skills', 'occupations', 'id', 'organization', 'title', 'description', 'experience_level', 'type', 'location', 'location_code', 'upload_date', 'source', 'source_id']"""
        
        # Remove skills column
        df = df.drop('skills', axis=1)
        logger.info(f"Removed 'skills' column. Updated columns: {list(df.columns)}")
        
        # # Save first 100 rows
        # output_path = os.path.join(output_dir, "first_100_jobs.csv")
        # df.head(100).to_csv(output_path, index=False, encoding='utf-8')
        # logger.info(f"Saved first 100 rows to: {output_path}")
        
        # # TODO: Add remaining processing steps here
        # # For now, return the DataFrame to avoid AttributeError
        # # Later, this should return a structure similar to skills_analysis (with comparison data)
        # logger.info(f"Returning DataFrame with {len(df)} rows")
        # return df

# Create skills matrix using MultiLabelBinarizer (efficient approach)
        logger.info("Creating skills matrix using MultiLabelBinarizer")
        
        # Ensure skills is a list type
        skills_lists = df["skills"].apply(lambda x: x if isinstance(x, list) else ([x] if x else []))
        logger.info(f"Processing {len(skills_lists)} job entries")
        
        # Create binary matrix
        mlb = MultiLabelBinarizer()
        skills_binary = mlb.fit_transform(skills_lists)
        
        logger.info(f"Found {len(mlb.classes_)} unique skills across all entries")
        logger.debug(f"Sample skills: {list(mlb.classes_[:10])}")
        
        # Create DataFrame with id column and skill columns
        skills_binary_df = pd.DataFrame(
            skills_binary,
            columns=mlb.classes_
        )

        # Concatenate with id, source_id, location_code columns
        skills_matrix_df = pd.concat([
            df[["id", "source_id", "location_code"]].reset_index(drop=True),
            skills_binary_df
        ], axis=1)
        
        logger.info(f"Created skills matrix with shape: {skills_matrix_df.shape} (rows x columns)")
        logger.debug(f"Skills matrix columns (first 10): {list(skills_matrix_df.columns[:11])}...")
        logger.debug(f"Skills matrix head:\n{skills_matrix_df.head()}")
        

        
        # Save skills matrix to CSV
        skills_binary_matrix = os.path.join(output_dir, "skills_matrix.csv")
        skills_matrix_df.to_csv(skills_binary_matrix, index=False, encoding='utf-8')
        logger.info(f"Saved skills matrix to: {skills_binary_matrix}")
        
        # Split skills matrix into "my_company" and "competition" datasets
        logger.info(f"Splitting skills matrix: first {my_company_rows} rows -> my_company, rest -> competition")
        
        # Validate my_company_rows parameter
        total_rows = len(skills_matrix_df)
        if my_company_rows > total_rows:
            logger.warning(f"my_company_rows ({my_company_rows}) exceeds total rows ({total_rows}). Using all rows for my_company.")
            my_company_rows = total_rows
        
        # Split the dataframe
        my_company_df = skills_matrix_df.iloc[:my_company_rows].copy()
        competition_df = skills_matrix_df.iloc[my_company_rows:].copy()
        
        logger.info(f"my_company dataset shape: {my_company_df.shape}")
        logger.info(f"competition dataset shape: {competition_df.shape}")
        

                
        # # Save split datasets
        # my_company_path = os.path.join(output_dir, "skills_matrix_my_company.csv")
        # competition_path = os.path.join(output_dir, "skills_matrix_competition.csv")
        
        # my_company_df.to_csv(my_company_path, index=False, encoding='utf-8')
        # competition_df.to_csv(competition_path, index=False, encoding='utf-8')
        
        # logger.info(f"Saved my_company dataset to: {my_company_path}")
        # logger.info(f"Saved competition dataset to: {competition_path}")
        
        # Create aggregated dataframes with sum of all rows
        logger.info("Creating aggregated sum dataframes")
        
        # Identify metadata columns (non-skill columns)
        metadata_cols = ["id", "source_id", "location_code"]
        skill_cols = [col for col in skills_matrix_df.columns if col not in metadata_cols]
        
        # Define file paths
        my_company_sum_path = os.path.join(output_dir, "skills_matrix_my_company_sum.csv")
        competition_sum_path = os.path.join(output_dir, "skills_matrix_competition_sum.csv")
        
        if not load_files:
            # Create aggregated dataframes using the external function
            my_company_sum = create_aggregated_skills_dataframe(my_company_df, skill_cols)
            competition_sum = create_aggregated_skills_dataframe(competition_df, skill_cols)

            logger.info(f"my_company aggregated sum shape: {my_company_sum.shape}")
            logger.info(f"competition aggregated sum shape: {competition_sum.shape}")
            
            # Save aggregated datasets
            my_company_sum.to_csv(my_company_sum_path, index=False, encoding='utf-8')
            competition_sum.to_csv(competition_sum_path, index=False, encoding='utf-8')
        else:
            my_company_sum = pd.read_csv(my_company_sum_path)
            competition_sum = pd.read_csv(competition_sum_path)
            logger.info(f"Loaded my_company aggregated sum from: {my_company_sum_path}")
            logger.info(f"Loaded competition aggregated sum from: {competition_sum_path}")

        return {
            'my_company_data': my_company_sum,
            'competition_data': competition_sum
        }
        
    except KeyError as e:
        logger.error(f"Missing expected key in source data: {e}")
        raise
    except Exception as e:
        logger.error(f"Error in preprocess_data: {e}", exc_info=True)
        raise


def create_occupations_level_dict():
    """Create a dictionary mapping skill URIs to their preferred labels."""
    try:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        mapping_file = os.path.join(base_dir, 'ESCO_mapping_occupations.xlsx')
        logger.info(f"Loading skills mapping from: {mapping_file}")
        
        occupations_mapping = pd.read_excel(mapping_file)
        logger.debug(f"Loaded {len(occupations_mapping)} occupations from mapping file")
        
        # Convert strings to lists
        occupations_mapping['levels'] = occupations_mapping['levels'].apply(eval)
        occupations_mapping['ancestors'] = occupations_mapping['ancestors'].apply(eval)
        occupations_mapping['children'] = occupations_mapping['children'].apply(eval)

        occupations_labels_dict = {}
        for index, row in occupations_mapping.iterrows():
            occupations_labels_dict[row['conceptUri']] = [row['preferredLabel'], row['levels']]
        
        logger.info(f"Created occupations dictionary with {len(occupations_labels_dict)} entries")
        return occupations_labels_dict
        
    except FileNotFoundError as e:
        logger.error(f"Occupations mapping file not found: {e}")
        raise
    except Exception as e:
        logger.error(f"Error creating occupations level dict: {e}")
        raise




def create_aggregated_skills_dataframe(df, skill_cols):
    """
    Create an aggregated dataframe with sum of skills and additional level rows.
    
    Args:
        df (pd.DataFrame): Input dataframe with skill columns
        skill_cols (list): List of skill column names to aggregate
        
    Returns:
        pd.DataFrame: Aggregated dataframe with sum and level information
    """
    # Create sum dataframe with only skill columns
    sum_df = df[skill_cols].sum().to_frame().T
    
    # Get skills level dictionary
    skills_level_dict = create_skills_level_dict()
    skills_level_dict = {k: v for (k, v) in skills_level_dict.items() if k in sum_df.columns}
    
    # Add rows for skills_levels, knowledge_levels, and traversal_levels
    for i in [1, 2, 3]:
        new_row = {key: value[i] for key, value in skills_level_dict.items()}
        new_row_df = pd.DataFrame([new_row])
        sum_df = pd.concat([sum_df, new_row_df], axis=0, ignore_index=True)
    
    # Rename columns to preferred labels
    sum_df = sum_df.rename(columns=lambda x: skills_level_dict.get(x)[0])
    
    # Sort columns by sum values in descending order
    sorted_columns = sum_df.iloc[0].sort_values(ascending=False).index
    sum_df = sum_df[sorted_columns]
    
    # Insert SKILL LEVEL column at the beginning
    sum_df.insert(0, 'SKILL LEVEL', ["sum", "skills_levels", "knowledge_levels", "traversal_levels"])
    
    return sum_df