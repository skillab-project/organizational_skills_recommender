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

# Import visualization function from separate module
from visualizations import visualize_skills_comparison

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),  # Console output
        logging.FileHandler('integration_jobs_analysis.log')  # File output
    ]
)
logger = logging.getLogger(__name__)


def _normalize_esco_values(values) -> set:
    normalized = set()
    for value in values or []:
        if value is None:
            continue
        normalized.add(str(value))
    return normalized


def _split_company_competition(
    df: pd.DataFrame,
    *,
    my_company_rows: int,
    company_skill_ids=None,
    company_occupation_ids=None,
):
    """Split by employee-derived ESCO signals, fallback to positional split."""
    company_skill_ids_set = _normalize_esco_values(company_skill_ids)
    company_occupation_ids_set = _normalize_esco_values(company_occupation_ids)

    use_employee_context = bool(company_skill_ids_set or company_occupation_ids_set)
    if not use_employee_context:
        logger.info(
            f"No employee ESCO context provided. Falling back to first {my_company_rows} rows split."
        )
        return df.iloc[:my_company_rows].copy(), df.iloc[my_company_rows:].copy()

    def _row_matches_company(row: pd.Series) -> bool:
        row_skills = _normalize_esco_values(row.get("skills", []))
        row_occupations = _normalize_esco_values(row.get("occupations", []))
        return bool(row_skills & company_skill_ids_set) or bool(row_occupations & company_occupation_ids_set)

    company_mask = df.apply(_row_matches_company, axis=1)
    my_company_df = df[company_mask].copy()
    competition_df = df[~company_mask].copy()

    logger.info(
        "Split using employee-management context: "
        f"company rows={len(my_company_df)}, competition rows={len(competition_df)}"
    )

    if my_company_df.empty:
        logger.warning(
            "Employee context produced 0 company rows. Falling back to first-N split for robustness."
        )
        return df.iloc[:my_company_rows].copy(), df.iloc[my_company_rows:].copy()

    return my_company_df, competition_df


def preprocess_data(
    source_data,
    llm_output_file="occupation_sector_llm.csv",
    save=False,
    my_company_rows=20,
    load_files=True,
    create_visualizations=True,
    n_skills=20,
    company_skill_ids=None,
    company_occupation_ids=None,
):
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
        logger.debug(f"Loaded {len(occupations_labels_dict)} occupation labels")
        # Show first 5 occupations labels as a sample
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
        
        # Note: We'll use occupations instead of skills for jobs analysis
        
# Create occupations matrix using MultiLabelBinarizer (efficient approach)
        logger.info("Creating occupations matrix using MultiLabelBinarizer")
        
        # Ensure occupations is a list type
        occupations_lists = df["occupations"].apply(lambda x: x if isinstance(x, list) else ([x] if x else []))
        logger.info(f"Processing {len(occupations_lists)} job entries")
        
        # Create binary matrix
        mlb = MultiLabelBinarizer()
        occupations_binary = mlb.fit_transform(occupations_lists)
        
        logger.info(f"Found {len(mlb.classes_)} unique occupations across all entries")
        logger.debug(f"Sample occupations: {list(mlb.classes_[:10])}")
        
        # Create DataFrame with id column and occupation columns
        occupations_binary_df = pd.DataFrame(
            occupations_binary,
            columns=mlb.classes_
        )

        # Concatenate with id, source_id, location_code columns
        occupations_matrix_df = pd.concat([
            df[["id", "source_id", "location_code"]].reset_index(drop=True),
            occupations_binary_df
        ], axis=1)
        
        logger.info(f"Created occupations matrix with shape: {occupations_matrix_df.shape} (rows x columns)")
        logger.debug(f"Occupations matrix columns (first 10): {list(occupations_matrix_df.columns[:11])}...")
        logger.debug(f"Occupations matrix head:\n{occupations_matrix_df.head()}")
        

        
        # Save occupations matrix to CSV
        occupations_binary_matrix = os.path.join(output_dir, "occupations_matrix.csv")
        occupations_matrix_df.to_csv(occupations_binary_matrix, index=False, encoding='utf-8')
        logger.info(f"Saved occupations matrix to: {occupations_binary_matrix}")
        
        # Split source rows by employee-management ESCO context (or fallback to first-N)
        total_rows = len(df)
        if my_company_rows > total_rows:
            logger.warning(
                f"my_company_rows ({my_company_rows}) exceeds total rows ({total_rows}). Using all rows for my_company."
            )
            my_company_rows = total_rows

        source_my_company_df, source_competition_df = _split_company_competition(
            df,
            my_company_rows=my_company_rows,
            company_skill_ids=company_skill_ids,
            company_occupation_ids=company_occupation_ids,
        )

        # Keep matrix columns aligned to selected source rows.
        my_company_df = occupations_matrix_df.loc[source_my_company_df.index].copy()
        competition_df = occupations_matrix_df.loc[source_competition_df.index].copy()
        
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
        
        # Identify metadata columns (non-occupation columns)
        metadata_cols = ["id", "source_id", "location_code"]
        occupation_cols = [col for col in occupations_matrix_df.columns if col not in metadata_cols]
        
        # Define file paths
        my_company_sum_path = os.path.join(output_dir, "occupations_matrix_my_company_sum.csv")
        competition_sum_path = os.path.join(output_dir, "occupations_matrix_competition_sum.csv")
        
        # Check if files exist and load_files is True
        if load_files and os.path.exists(my_company_sum_path) and os.path.exists(competition_sum_path):
            my_company_sum = pd.read_csv(my_company_sum_path)
            competition_sum = pd.read_csv(competition_sum_path)
            logger.info(f"Loaded my_company aggregated sum from: {my_company_sum_path}")
            logger.info(f"Loaded competition aggregated sum from: {competition_sum_path}")
        else:
            # Create aggregated dataframes using the external function
            my_company_sum = create_aggregated_occupations_dataframe(my_company_df, occupation_cols)
            competition_sum = create_aggregated_occupations_dataframe(competition_df, occupation_cols)

            logger.info(f"my_company aggregated sum shape: {my_company_sum.shape}")
            logger.info(f"competition aggregated sum shape: {competition_sum.shape}")
            
            # Save aggregated datasets
            my_company_sum.to_csv(my_company_sum_path, index=False, encoding='utf-8')
            competition_sum.to_csv(competition_sum_path, index=False, encoding='utf-8')
            logger.info(f"Saved aggregated datasets")

        occupations_comparison = compare_occupations(my_company_sum, competition_sum, n_occupations=n_skills)
        logger.info(f"Occupations comparison completed for top {n_skills} occupations")
        
        # Create visualizations if requested
        if create_visualizations:
            vis_output_dir = os.path.join(output_dir, "visualizations")
            logger.info(f"Creating visualizations in {vis_output_dir}")
            # Import visualization function
            from visualizations import visualize_occupations_comparison
            visualize_occupations_comparison(
                comparison_results=occupations_comparison,
                my_company_df=my_company_sum,
                competition_df=competition_sum,
                output_dir=vis_output_dir,
                n_occupations=n_skills,
                normalize=True,  # Normalize by default
                plots_to_create=None  # Create all plots by default (or specify ['differences', 'unique', 'bar_chart', 'radar', 'bubble'])
            )
        
        # Return results and dataframes for further analysis
        return {
            'comparison': occupations_comparison,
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
        logger.info(f"Loading occupations mapping from: {mapping_file}")
        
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




def create_aggregated_occupations_dataframe(df, occupation_cols):
    """
    Create an aggregated dataframe with sum of occupations and additional level rows.
    
    Args:
        df (pd.DataFrame): Input dataframe with occupation columns
        occupation_cols (list): List of occupation column names to aggregate
        
    Returns:
        pd.DataFrame: Aggregated dataframe with sum and level information
    """
    # Create sum dataframe with only occupation columns
    sum_df = df[occupation_cols].sum().to_frame().T
    
    # Get occupations level dictionary
    occupations_level_dict = create_occupations_level_dict()
    occupations_level_dict = {k: v for (k, v) in occupations_level_dict.items() if k in sum_df.columns}
    
    # Add row for occupation levels
    new_row = {key: value[1] for key, value in occupations_level_dict.items()}
    new_row_df = pd.DataFrame([new_row])
    sum_df = pd.concat([sum_df, new_row_df], axis=0, ignore_index=True)
    
    # Rename columns to preferred labels
    sum_df = sum_df.rename(columns=lambda x: occupations_level_dict.get(x, [x])[0])
    
    # Sort columns by sum values in descending order
    sorted_columns = sum_df.iloc[0].sort_values(ascending=False).index
    sum_df = sum_df[sorted_columns]
    
    # Insert OCCUPATION LEVEL column at the beginning
    sum_df.insert(0, 'OCCUPATION LEVEL', ["sum", "levels"])
    
    return sum_df


def compare_occupations(my_company_df: pd.DataFrame = None, 
                        competition_df: pd.DataFrame = None,
                        n_occupations: int = 10) -> Dict[str, pd.DataFrame]:
    """
    Compare top n occupations between company and competition using aggregated occupation data.
    
    Args:
        my_company_df (pd.DataFrame): Company occupation data with aggregated sums
        competition_df (pd.DataFrame): Competition occupation data with aggregated sums
        n_occupations (int): Number of top occupations to compare (default: 10)
        
    Returns:
        Dict containing DataFrames for common, only-in-company, and only-in-competition occupations
    """
    
    if my_company_df is None or competition_df is None:
        logger.error("Both company and competition data must be provided.")
        return None
    
    # Get only the first row (sum row) and exclude 'OCCUPATION LEVEL' column if present
    my_company_first_row = my_company_df.iloc[0].copy()
    competition_first_row = competition_df.iloc[0].copy()
    
    # Remove 'OCCUPATION LEVEL' column if it exists
    if 'OCCUPATION LEVEL' in my_company_first_row.index:
        my_company_first_row = my_company_first_row.drop('OCCUPATION LEVEL')
    if 'OCCUPATION LEVEL' in competition_first_row.index:
        competition_first_row = competition_first_row.drop('OCCUPATION LEVEL')
    
    # Convert to numeric (handles string values from CSV)
    my_company_first_row = pd.to_numeric(my_company_first_row, errors='coerce')
    competition_first_row = pd.to_numeric(competition_first_row, errors='coerce')
    
    # Normalize: convert raw counts to proportions (divide by total sum)
    my_company_total = my_company_first_row.sum()
    competition_total = competition_first_row.sum()
    if my_company_total > 0:
        my_company_first_row = my_company_first_row / my_company_total
    if competition_total > 0:
        competition_first_row = competition_first_row / competition_total
    
    # Find ALL occupations present in both datasets (non-zero in both)
    my_nonzero = my_company_first_row[my_company_first_row > 0].index
    comp_nonzero = competition_first_row[competition_first_row > 0].index
    all_common = my_nonzero.intersection(comp_nonzero)
    
    # Sort common occupations by competition weight descending, keep top n_occupations
    common_sorted_by_competition = competition_first_row[all_common].sort_values(ascending=False)
    common_columns = common_sorted_by_competition.index[:n_occupations]
    logger.info(f"Common occupations (top {n_occupations} by competition weight): {list(common_columns)}")
    
    # only_in_company: top n_occupations from my_company that are NOT in common set
    my_company_only = my_company_first_row.drop(common_columns, errors='ignore')
    my_company_only = my_company_only[my_company_only > 0].sort_values(ascending=False)
    only_in_my_company = my_company_only.index[:n_occupations]
    logger.info(f"Occupations only in company (top {n_occupations}): {list(only_in_my_company)}")
    
    # only_in_competition: top n_occupations from competition that are NOT in common set
    competition_only = competition_first_row.drop(common_columns, errors='ignore')
    competition_only = competition_only[competition_only > 0].sort_values(ascending=False)
    only_in_competition = competition_only.index[:n_occupations]
    logger.info(f"Missing occupations - only in competition (top {n_occupations}): {list(only_in_competition)}")
    
    # Create results dictionary
    results = {}
    
    # For common occupations, calculate and sort by competition weight descending
    if len(common_columns) > 0:
        common_occupations_diff = pd.DataFrame()
        common_occupations_diff['occupation'] = common_columns
        common_occupations_diff['company_count'] = my_company_first_row[common_columns].values
        common_occupations_diff['competition_count'] = competition_first_row[common_columns].values
        common_occupations_diff['difference'] = common_occupations_diff['company_count'] - common_occupations_diff['competition_count']
        common_occupations_diff = common_occupations_diff.sort_values('competition_count', ascending=False)
        
        logger.info(f"Common occupations sorted by competition weight:\n{common_occupations_diff}")
        results['common'] = common_occupations_diff
    else:
        logger.warning("No common occupations found between the two distributions")
        results['common'] = pd.DataFrame()
    
    # Occupations only in company
    if len(only_in_my_company) > 0:
        only_company_df = pd.DataFrame()
        only_company_df['occupation'] = only_in_my_company
        only_company_df['company_count'] = my_company_first_row[only_in_my_company].values
        only_company_df = only_company_df.sort_values('company_count', ascending=False)
        results['only_in_company'] = only_company_df
    else:
        results['only_in_company'] = pd.DataFrame()
    
    # Occupations only in competition (missing occupations)
    if len(only_in_competition) > 0:
        only_competition_df = pd.DataFrame()
        only_competition_df['occupation'] = only_in_competition
        only_competition_df['competition_count'] = competition_first_row[only_in_competition].values
        only_competition_df = only_competition_df.sort_values('competition_count', ascending=False)
        results['only_in_competition'] = only_competition_df
    else:
        results['only_in_competition'] = pd.DataFrame()
    
    # Print summary
    logger.info(f"\nOccupations comparison summary (top {n_occupations}):")
    logger.info(f"Common occupations: {len(common_columns)}")
    logger.info(f"Occupations only in company: {len(only_in_my_company)}")
    logger.info(f"Missing occupations (only in competition): {len(only_in_competition)}")
    
    return results