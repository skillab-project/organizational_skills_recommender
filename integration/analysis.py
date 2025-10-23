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
        logging.FileHandler('integration_analysis.log')  # File output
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
        dict: Dictionary containing 'comparison', 'my_company_data', 'competition_data'
    """
    try:
        # Set up output directory
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        output_dir = os.path.join(base_dir, "Data", "integration")
        os.makedirs(output_dir, exist_ok=True)
        logger.info(f"Output directory: {output_dir}")
        temp_skills_data = os.path.join(output_dir, "raw_skills_data.csv")

        # Load skills mapping
        skill_labels_dict = create_skills_level_dict()
        logger.debug(f"Loaded {len(skill_labels_dict)} skill labels")
        # Show first 5 skill labels as a sample
        sample_skills = dict(list(skill_labels_dict.items())[:5])
        logger.info(f"Sample skill labels: {sample_skills}")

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
        # breakpoint()

        # skills_data = df[["id","skills", "source_id", "location_code"]]
        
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
        
        skills_comparison = compare_skills(my_company_sum, competition_sum, n_skills=n_skills)
        logger.info(f"Skills comparison completed for top {n_skills} skills")
        
        # Create visualizations if requested
        if create_visualizations:
            vis_output_dir = os.path.join(output_dir, "visualizations")
            logger.info(f"Creating visualizations in {vis_output_dir}")
            visualize_skills_comparison(
                comparison_results=skills_comparison,
                my_company_df=my_company_sum,
                competition_df=competition_sum,
                output_dir=vis_output_dir,
                n_skills=n_skills,
                normalize=True,  # Normalize by default
                plots_to_create=None  # Create all plots by default (or specify ['differences', 'unique', 'bar_chart', 'radar', 'bubble'])
            )
        
        # Return results and dataframes for further analysis
        return {
            'comparison': skills_comparison,
            'my_company_data': my_company_sum,
            'competition_data': competition_sum
        }


        
    except KeyError as e:
        logger.error(f"Missing expected key in source data: {e}")
        raise
    except Exception as e:
        logger.error(f"Error in recommend_jobs: {e}", exc_info=True)
        raise




def create_skills_level_dict():
    """Create a dictionary mapping skill URIs to their preferred labels."""
    try:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        mapping_file = os.path.join(base_dir, 'new_ESCO_mapping.xlsx')
        logger.info(f"Loading skills mapping from: {mapping_file}")
        
        skills_mapping = pd.read_excel(mapping_file)
        logger.debug(f"Loaded {len(skills_mapping)} skills from mapping file")
        
        # Convert strings to lists
        skills_mapping['skills_levels'] = skills_mapping['skills_levels'].apply(eval)
        skills_mapping['knowledge_levels'] = skills_mapping['knowledge_levels'].apply(eval)
        skills_mapping['traversal_levels'] = skills_mapping['traversal_levels'].apply(eval)
        skills_mapping['skills_ancestors'] = skills_mapping['skills_ancestors'].apply(eval)
        skills_mapping['knowledge_ancestors'] = skills_mapping['knowledge_ancestors'].apply(eval)
        skills_mapping['traversal_ancestors'] = skills_mapping['traversal_ancestors'].apply(eval)
        skills_mapping['children'] = skills_mapping['children'].apply(eval)

        skill_labels_dict = {}
        for index, row in skills_mapping.iterrows():
            skill_labels_dict[row['conceptUri']] = [row['preferredLabel'], row['skills_levels'], row['knowledge_levels'], row['traversal_levels']]
        
        logger.info(f"Created skills dictionary with {len(skill_labels_dict)} entries")
        return skill_labels_dict
        
    except FileNotFoundError as e:
        logger.error(f"Skills mapping file not found: {e}")
        raise
    except Exception as e:
        logger.error(f"Error creating skills level dict: {e}")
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


def compare_skills(sorted_my_ad_df: pd.DataFrame = None, 
                    renamed_sorted_normalized_df: pd.DataFrame = None,
                    n_skills: int = 10) -> Dict[str, pd.DataFrame]:
    """
    Compare top n skills between job ad and sector average using the approach from filtered_jobs_analysis.
    
    Args:
        sorted_my_ad_df (pd.DataFrame, optional): Job ad skills data. If None, uses self.sorted_my_ad_df
        renamed_sorted_normalized_df (pd.DataFrame, optional): Sector skills data. If None, uses self.renamed_sorted_normalized_df
        n_skills (int): Number of top skills to compare
        
    Returns:
        Dict containing DataFrames for common, only-in-ad, and only-in-sector skills
    """

        
    if sorted_my_ad_df is None or renamed_sorted_normalized_df is None:
        print("Both job ad and sector data must be processed first.")
        return None
    
    # Get only the first row (sum row) and exclude 'SKILL LEVEL' column if present
    my_ad_first_row = sorted_my_ad_df.iloc[0].copy()
    sector_first_row = renamed_sorted_normalized_df.iloc[0].copy()
    
    # Remove 'SKILL LEVEL' column if it exists
    if 'SKILL LEVEL' in my_ad_first_row.index:
        my_ad_first_row = my_ad_first_row.drop('SKILL LEVEL')
    if 'SKILL LEVEL' in sector_first_row.index:
        sector_first_row = sector_first_row.drop('SKILL LEVEL')
    
    # Convert to numeric (handles string values from CSV)
    my_ad_first_row = pd.to_numeric(my_ad_first_row, errors='coerce')
    sector_first_row = pd.to_numeric(sector_first_row, errors='coerce')
    
    # Get skill columns (first n_skills)
    my_ad_skills = my_ad_first_row.index[:n_skills]
    sector_skills = sector_first_row.index[:n_skills]
    
    # Find common skills - well represented
    common_columns = my_ad_skills.intersection(sector_skills)
    print("Common skills:", common_columns)
    
    # Find columns unique to my company
    only_in_my_company = my_ad_skills.difference(sector_skills)
    print("\nSkills only in my job ad:", only_in_my_company)
    
    # Find columns unique to the sector - missing in my company
    only_in_sector = sector_skills.difference(my_ad_skills)
    print("\nMissing skills (only in sector):", only_in_sector)
    
    # Create results dictionary
    results = {}
    
    # For common skills, calculate and sort by probability difference
    if len(common_columns) > 0:  # Only create DataFrame if there are common skills
        common_skills_diff = pd.DataFrame()
        common_skills_diff['skill'] = common_columns
        common_skills_diff['my_ad_prob'] = my_ad_first_row[common_columns].values
        common_skills_diff['sector_prob'] = sector_first_row[common_columns].values
        common_skills_diff['difference'] = common_skills_diff['my_ad_prob'] - common_skills_diff['sector_prob']
        common_skills_diff = common_skills_diff.sort_values('difference', ascending=False)
        
        print("\nCommon skills sorted by probability difference:")
        print(common_skills_diff)
        results['common'] = common_skills_diff
    else:
        print("\nNo common skills found between the two distributions")
        results['common'] = pd.DataFrame()
    
    # Skills only in job ad
    if len(only_in_my_company) > 0:
        only_ad_df = pd.DataFrame()
        only_ad_df['skill'] = only_in_my_company
        only_ad_df['my_ad_prob'] = my_ad_first_row[only_in_my_company].values
        only_ad_df = only_ad_df.sort_values('my_ad_prob', ascending=False)
        results['only_in_ad'] = only_ad_df
    else:
        results['only_in_ad'] = pd.DataFrame()
    
    # Skills only in sector (missing skills)
    if len(only_in_sector) > 0:
        only_sector_df = pd.DataFrame()
        only_sector_df['skill'] = only_in_sector
        only_sector_df['sector_prob'] = sector_first_row[only_in_sector].values
        only_sector_df = only_sector_df.sort_values('sector_prob', ascending=False)
        results['only_in_sector'] = only_sector_df
    else:
        results['only_in_sector'] = pd.DataFrame()
    
    # Print summary
    print(f"\nSkills comparison summary (top {n_skills}):")
    print(f"Common skills: {len(common_columns)}")
    print(f"Skills only in job ad: {len(only_in_my_company)}")
    print(f"Missing skills (only in sector): {len(only_in_sector)}")
    
    return results


def visualize_skills_comparison(
    comparison_results: Dict[str, pd.DataFrame],
    my_company_df: pd.DataFrame,
    competition_df: pd.DataFrame,
    output_dir: str = "./visualizations",
    n_skills: int = 20,
    normalize: bool = True,
    plots_to_create: List[str] = None
):
    """
    Create visualizations for skills comparison results.
    
    Args:
        comparison_results: Dictionary returned from compare_skills() with keys:
                           'common', 'only_in_ad', 'only_in_sector'
        my_company_df: DataFrame with company skills (from create_aggregated_skills_dataframe)
        competition_df: DataFrame with competition skills (from create_aggregated_skills_dataframe)
        output_dir: Directory to save visualizations
        n_skills: Number of top skills to visualize
        normalize: Whether to normalize the data (divide by sum). Default: True
        plots_to_create: List of plots to create. Options: 
                        ['differences', 'unique', 'bar_chart', 'radar', 'bubble']
                        If None, creates all plots.
        
    Returns:
        None (saves visualizations to output_dir)
    """
    # Define available plots
    available_plots = {
        'differences': 'Skills Weight Differences Plot',
        'unique': 'Unique Skills Analysis',
        'bar_chart': 'Top Skills Bar Chart Comparison',
        'radar': 'Skills Radar Plot',
        'bubble': 'Skills Bubble Chart'
    }
    
    # If no plots specified, create all
    if plots_to_create is None:
        plots_to_create = list(available_plots.keys())
    
    # Validate plot names
    invalid_plots = set(plots_to_create) - set(available_plots.keys())
    if invalid_plots:
        raise ValueError(f"Invalid plot names: {invalid_plots}. Valid options: {list(available_plots.keys())}")
    
    # Create output directory if it doesn't exist
    os.makedirs(output_dir, exist_ok=True)
    
    print("\n" + "="*70)
    print("🎨 CREATING SKILLS COMPARISON VISUALIZATIONS")
    print("="*70)
    print(f"📁 Saving to: {output_dir}")
    print(f"📊 Plots to create: {', '.join([available_plots[p] for p in plots_to_create])}")
    print(f"📏 Normalization: {'Enabled' if normalize else 'Disabled'}")
    
    # Get first row (sum row) and remove SKILL LEVEL column
    my_company_first_row = my_company_df.iloc[0].copy()
    competition_first_row = competition_df.iloc[0].copy()
    
    if 'SKILL LEVEL' in my_company_first_row.index:
        my_company_first_row = my_company_first_row.drop('SKILL LEVEL')
    if 'SKILL LEVEL' in competition_first_row.index:
        competition_first_row = competition_first_row.drop('SKILL LEVEL')
    
    # Convert to numeric
    my_company_first_row = pd.to_numeric(my_company_first_row, errors='coerce')
    competition_first_row = pd.to_numeric(competition_first_row, errors='coerce')
    
    # Normalize if requested
    if normalize:
        my_company_sum = my_company_first_row.sum()
        competition_sum = competition_first_row.sum()
        
        if my_company_sum > 0:
            my_company_first_row = my_company_first_row / my_company_sum
        if competition_sum > 0:
            competition_first_row = competition_first_row / competition_sum
        
        print(f"✓ Data normalized")
    
    # Define y-axis label based on normalization
    y_label = 'Normalized Weight' if normalize else 'Weight'
    
    # 1. Skills Weight Differences Plot
    if 'differences' in plots_to_create:
        print("\n📈 Creating Skills Weight Differences Plot...")
        common_skills_df = comparison_results.get('common', pd.DataFrame())
        
        if not common_skills_df.empty:
            plt.figure(figsize=(14, 10))
            
            # Normalize comparison data if needed
            if normalize:
                total_my = common_skills_df['my_ad_prob'].sum()
                total_sector = common_skills_df['sector_prob'].sum()
                if total_my > 0:
                    common_skills_df['my_ad_prob'] = common_skills_df['my_ad_prob'] / total_my
                if total_sector > 0:
                    common_skills_df['sector_prob'] = common_skills_df['sector_prob'] / total_sector
                common_skills_df['difference'] = common_skills_df['my_ad_prob'] - common_skills_df['sector_prob']
            
            differences = common_skills_df['difference']
            skills = common_skills_df['skill']
            
            # Create bar plot
            bars = plt.bar(range(len(skills)), differences, 
                          color=['red' if x < 0 else 'blue' for x in differences],
                          alpha=0.7)
            
            # Add scatter overlay for actual probabilities
            y_job_ad = common_skills_df['my_ad_prob']
            y_sector = common_skills_df['sector_prob']
            
            plt.scatter(range(len(skills)), y_job_ad, color='blue', s=150, 
                       alpha=0.8, label='My Company', zorder=5, edgecolors='black', linewidths=1)
            plt.scatter(range(len(skills)), y_sector, color='red', s=150, 
                       alpha=0.8, label='Competition', zorder=5, edgecolors='black', linewidths=1)
            
            plt.axhline(y=0, color='black', linestyle='-', alpha=0.3)
            plt.xticks(range(len(skills)), skills, rotation=45, ha='right', fontsize=10)
            plt.xlabel('Skills', fontsize=12, fontweight='bold')
            plt.ylabel(f'{y_label} Difference', fontsize=12, fontweight='bold')
            plt.title(f'Skills {y_label} Differences (Company vs Competition)', fontsize=14, fontweight='bold')
            plt.legend(fontsize=11)
            plt.grid(True, alpha=0.3)
            plt.tight_layout()
            
            output_path = os.path.join(output_dir, "01_skills_weight_differences.png")
            plt.savefig(output_path, dpi=300, bbox_inches='tight')
            plt.close()
            print(f"✓ Saved: {output_path}")
    
    # 2. Unique Skills Analysis
    if 'unique' in plots_to_create:
        print("\n🔍 Creating Unique Skills Analysis...")
        only_ad_df = comparison_results.get('only_in_ad', pd.DataFrame()).copy()
        only_sector_df = comparison_results.get('only_in_sector', pd.DataFrame()).copy()
        
        # Normalize unique skills if needed
        if normalize and not only_ad_df.empty:
            total = only_ad_df['my_ad_prob'].sum()
            if total > 0:
                only_ad_df['my_ad_prob'] = only_ad_df['my_ad_prob'] / total
        
        if normalize and not only_sector_df.empty:
            total = only_sector_df['sector_prob'].sum()
            if total > 0:
                only_sector_df['sector_prob'] = only_sector_df['sector_prob'] / total
        
        if not only_ad_df.empty or not only_sector_df.empty:
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(18, 10))
            
            # Plot unique job ad skills
            if not only_ad_df.empty:
                only_ad_top = only_ad_df.head(10)
                ax1.barh(range(len(only_ad_top)), only_ad_top['my_ad_prob'], color='blue', alpha=0.7, edgecolor='black')
                ax1.set_yticks(range(len(only_ad_top)))
                ax1.set_yticklabels(only_ad_top['skill'], fontsize=11)
                ax1.set_xlabel(y_label, fontsize=12, fontweight='bold')
                ax1.set_title('Skills Unique to My Company', fontsize=13, fontweight='bold')
                ax1.invert_yaxis()
                ax1.grid(True, alpha=0.3, axis='x')
            
            # Plot unique sector skills
            if not only_sector_df.empty:
                only_sector_top = only_sector_df.head(10)
                ax2.barh(range(len(only_sector_top)), only_sector_top['sector_prob'], color='red', alpha=0.7, edgecolor='black')
                ax2.set_yticks(range(len(only_sector_top)))
                ax2.set_yticklabels(only_sector_top['skill'], fontsize=11)
                ax2.set_xlabel(y_label, fontsize=12, fontweight='bold')
                ax2.set_title('Skills Unique to Competition', fontsize=13, fontweight='bold')
                ax2.invert_yaxis()
                ax2.grid(True, alpha=0.3, axis='x')
            
            plt.tight_layout()
            output_path = os.path.join(output_dir, "02_unique_skills_analysis.png")
            plt.savefig(output_path, dpi=300, bbox_inches='tight')
            plt.close()
            print(f"✓ Saved: {output_path}")
    
    # 3. Top Skills Bar Chart Comparison
    if 'bar_chart' in plots_to_create:
        print("\n📊 Creating Top Skills Comparison Bar Chart...")
        plt.figure(figsize=(16, 10))
        
        # Get top n_skills from each dataset
        my_skills = my_company_first_row.head(n_skills)
        comp_skills = competition_first_row.head(n_skills)
        
        print(f"  → My Company top {n_skills}: {len(my_skills)} skills")
        print(f"  → Competition top {n_skills}: {len(comp_skills)} skills")
        
        # Create UNION: show all skills that are in top n_skills of EITHER dataset
        # This maintains my_company's ordering and appends competition-only skills
        all_skills = list(my_skills.index)
        for skill in comp_skills.index:
            if skill not in all_skills:
                all_skills.append(skill)
        
        # Calculate and log overlap statistics
        common_count = len(set(my_skills.index).intersection(set(comp_skills.index)))
        only_company = len(set(my_skills.index) - set(comp_skills.index))
        only_competition = len(set(comp_skills.index) - set(my_skills.index))
        
        print(f"  → Common (in both top {n_skills}): {common_count}")
        print(f"  → Only in company top {n_skills}: {only_company}")
        print(f"  → Only in competition top {n_skills}: {only_competition}")
        print(f"  → Total bars in chart: {len(all_skills)} (union of both top {n_skills})")
        
        # Get values for all skills
        my_values = [my_company_first_row.get(skill, 0) for skill in all_skills]
        comp_values = [competition_first_row.get(skill, 0) for skill in all_skills]
        
        # Print skills breakdown
        print(f"\n  📋 Showing {len(all_skills)} skills (union of top {n_skills} from each):")
        
        # First 10 from company's top n_skills
        print(f"\n  🔵 My Company's top {n_skills} (showing first 10):")
        for i, skill in enumerate(list(my_skills.index)[:10], 1):
            comp_val = competition_first_row.get(skill, 0)
            my_val = my_company_first_row[skill]
            in_comp_top = "✓" if skill in comp_skills.index else "✗"
            print(f"     {i:2d}. {skill}: Company={my_val:.4f}, Comp={comp_val:.4f} [{in_comp_top}]")
        
        # Competition skills not in company's top n_skills
        comp_only = [s for s in comp_skills.index if s not in my_skills.index]
        if comp_only:
            print(f"\n  🔴 Competition's top {n_skills} NOT in company's top {n_skills} ({len(comp_only)}):")
            for i, skill in enumerate(comp_only[:5], 1):  # Show first 5
                comp_val = competition_first_row[skill]
                my_val = my_company_first_row.get(skill, 0)
                print(f"     {i:2d}. {skill}: Company={my_val:.4f}, Comp={comp_val:.4f}")
            if len(comp_only) > 5:
                print(f"     ... and {len(comp_only) - 5} more")
        
        print(f"\n  [✓ = also in competition's top {n_skills}, ✗ = not in competition's top {n_skills}]")
        
        x = np.arange(len(all_skills))
        width = 0.35
        
        plt.bar(x - width/2, my_values, width, label='My Company', alpha=0.8, color='blue', edgecolor='black')
        plt.bar(x + width/2, comp_values, width, label='Competition', alpha=0.8, color='red', edgecolor='black')
        
        plt.xlabel('Skills (Company priority order, then Competition)', fontsize=12, fontweight='bold')
        plt.ylabel(y_label, fontsize=12, fontweight='bold')
        plt.title(f'Union of Top {n_skills} Skills from Each Dataset (n={len(all_skills)} total)', fontsize=14, fontweight='bold')
        plt.xticks(x, all_skills, rotation=45, ha='right', fontsize=10)
        plt.legend(fontsize=11)
        plt.grid(True, alpha=0.3, axis='y')
        plt.tight_layout()
        
        output_path = os.path.join(output_dir, "03_top_skills_bar_chart.png")
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"✓ Saved: {output_path}")
    
    # 4. Radar Plot
    if 'radar' in plots_to_create:
        print("\n🕸️ Creating Skills Radar Plot...")
        
        # Get top skills from both datasets
        sector_skills = competition_first_row.head(n_skills).index
        my_ad_skills = my_company_first_row.head(n_skills).index
        
        # Create union of skills for comparison
        skills = list(set(sector_skills).union(my_ad_skills))
        
        # Get values for common skills, fill missing with 0
        sector_values = []
        my_ad_values = []
        
        for skill in skills:
            sector_val = competition_first_row.get(skill, 0)
            ad_val = my_company_first_row.get(skill, 0)
            sector_values.append(sector_val)
            my_ad_values.append(ad_val)
        
        # Convert to numpy arrays
        sector_values = np.array(sector_values)
        my_ad_values = np.array(my_ad_values)
        
        # Always normalize for radar plot (for better visualization)
        # But only if not already normalized
        if not normalize:
            if sector_values.sum() > 0:
                sector_values = sector_values / sector_values.sum()
            if my_ad_values.sum() > 0:
                my_ad_values = my_ad_values / my_ad_values.sum()
        
        # Create radar chart
        fig_radar = go.Figure()
        
        fig_radar.add_trace(go.Scatterpolar(
            r=sector_values,
            theta=skills,
            fill='toself',
            name='Competition',
            line_color='red',
            opacity=0.6
        ))
        
        fig_radar.add_trace(go.Scatterpolar(
            r=my_ad_values,
            theta=skills,
            fill='toself',
            name='My Company',
            line_color='blue',
            opacity=0.6
        ))
        
        title_text = f'Skills Comparison Radar Plot ({y_label})'
        
        fig_radar.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, max(np.max(sector_values), np.max(my_ad_values)) * 1.1]
                )),
            showlegend=True,
            title=dict(
                text=title_text,
                font=dict(size=16, family='Arial, sans-serif', color='black')
            ),
            font=dict(size=12),
            width=900,
            height=700
        )
        
        output_path = os.path.join(output_dir, "04_skills_radar_plot.html")
        fig_radar.write_html(output_path)
        print(f"✓ Saved: {output_path}")
    
    # 5. Bubble Chart
    if 'bubble' in plots_to_create:
        print("\n🫧 Creating Skills Bubble Chart...")
        
        # Get top skills from both datasets
        all_skills = list(set(my_company_first_row.head(n_skills).index).union(
            set(competition_first_row.head(n_skills).index)))
        
        sector_values = []
        my_ad_values = []
        
        for skill in all_skills:
            sector_val = competition_first_row.get(skill, 0)
            ad_val = my_company_first_row.get(skill, 0)
            sector_values.append(sector_val)
            my_ad_values.append(ad_val)
        
        # Create DataFrame for bubble chart
        data_list = []
        for i, skill in enumerate(all_skills):
            data_list.append({'Skill': skill, 'Type': 'Competition', 'Value': sector_values[i]})
            data_list.append({'Skill': skill, 'Type': 'My Company', 'Value': my_ad_values[i]})
        
        df_bubble = pd.DataFrame(data_list)
        
        # Create bubble chart
        title_text = f'Skills Comparison Bubble Chart ({y_label})'
        fig_bubble = px.scatter(
            df_bubble, 
            x='Skill', 
            y='Value', 
            color='Type', 
            size='Value',
            title=title_text,
            hover_name='Skill',
            size_max=60,
            color_discrete_map={'My Company': 'blue', 'Competition': 'red'},
            labels={'Value': y_label}
        )
        
        fig_bubble.update_layout(
            xaxis_tickangle=-45,
            width=1200,
            height=700,
            title=dict(font=dict(size=16)),
            font=dict(size=12)
        )
        
        output_path = os.path.join(output_dir, "05_skills_bubble_chart.html")
        fig_bubble.write_html(output_path)
        print(f"✓ Saved: {output_path}")
    
    print("\n" + "="*70)
    print("✅ VISUALIZATION CREATION COMPLETED!")
    print("="*70)
    print(f"\n📂 All files saved to: {output_dir}")
    print(f"📊 Created {len(plots_to_create)} visualization(s)\n")






# ----------------- LLM Classification -----------------

# -----------------

def classify_jobs_with_llm(
    input_file,
    output_file=None,
    model_name="meta-llama/Meta-Llama-3-8B-Instruct",
    use_quantization=False
):
    """
    Classify jobs using LLM to extract occupational and sector labels.
   
    Args:
        input_file (str): Path to input CSV file with columns: title, description, source_id
        output_file (str, optional): Path to save output CSV. If None, results are returned but not saved.
        model_name (str): Name of the LLM model to use (default: meta-llama/Meta-Llama-3-8B-Instruct)
        use_quantization (bool): Whether to use quantization (default: False)
       
    Returns:
        pd.DataFrame: DataFrame with columns: source_id, occupations, sectors
       
    Example usage:
        # Without saving (returns DataFrame only)
        df_results = classify_jobs_with_llm(
            input_file="Data/filtered_jobs/occupations_SE_GAP_analysis.csv",
            model_name="meta-llama/Meta-Llama-3-8B-Instruct",
            use_quantization=True
        )
       
        # With saving
        df_results = classify_jobs_with_llm(
            input_file="Data/filtered_jobs/occupations_SE_GAP_analysis.csv",
            output_file="Data/classified_ads/filtered_jobs_classifications_ESCO.csv",
            model_name="meta-llama/Meta-Llama-3-8B-Instruct",
            use_quantization=True
        )
    """
    try:
        logger.info(f"Starting LLM classification with model: {model_name}")
        logger.debug(f"Input file: {input_file}")
        logger.debug(f"Output file: {output_file}")
        logger.debug(f"Quantization enabled: {use_quantization}")
        
        # Import the classification function from the organizational_skills_recommender module
        base_parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        org_skills_path = os.path.join(base_parent_dir, 'organizational_skills_recommender')
        sys.path.insert(0, org_skills_path)
        logger.debug(f"Added to sys.path: {org_skills_path}")
        
        from llm_classification import classify_jobs
        
        # Run classification
        df_results = classify_jobs(
            input_file=input_file,
            output_file=output_file,
            model_name=model_name,
            use_quantization=use_quantization
        )
        
        logger.info(f"LLM classification completed. Results shape: {df_results.shape}")
        return df_results
        
    except ImportError as e:
        logger.error(f"Failed to import llm_classification module: {e}")
        raise
    except Exception as e:
        logger.error(f"Error in classify_jobs_with_llm: {e}", exc_info=True)
        raise


def recommend_jobs(source_data, llm_output_file="occupation_sector_llm.csv", save=False, my_company_rows=50):
    """
    Process job data and generate recommendations using LLM classification.
    
    Args:
        source_data (dict): Job data from SKILLAB Tracker API
        llm_output_file (str): Output filename for LLM classification results
        save (bool): Whether to save results to Excel file
        my_company_rows (int): Number of rows to assign to "my_company" dataset (default: 50)
        
    Returns:
        DataFrame: LLM classification results
    """
    try:
        # Set up output directory
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        output_dir = os.path.join(base_dir, "Data", "integration")
        os.makedirs(output_dir, exist_ok=True)
        logger.info(f"Output directory: {output_dir}")
        temp_raw_data = os.path.join(output_dir, "raw_data.csv")

        # Load skills mapping
        skill_labels_dict = create_skills_level_dict()
        logger.debug(f"Loaded {len(skill_labels_dict)} skill labels")
        # Show first 5 skill labels as a sample
        sample_skills = dict(list(skill_labels_dict.items())[:5])
        logger.info(f"Sample skill labels: {sample_skills}")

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
        breakpoint()
        
        raw_data = df[["source_id", "title", "location", "description"]]
        raw_data.to_csv(temp_raw_data, index=False, encoding='utf-8')
        logger.info(f"Saved raw data to: {temp_raw_data}")
        
        # Run LLM classification and save results
        output_file = os.path.join(output_dir, llm_output_file)
        logger.info(f"Starting LLM classification, output file: {output_file}")

        llm_results = classify_jobs_with_llm(
            temp_raw_data,
            output_file=output_file,
            model_name="meta-llama/Meta-Llama-3-8B-Instruct",
            use_quantization=False
        )
        logger.info("LLM classification completed successfully")

        # Optional: Save results to Excel
        if save:
            logger.info("Saving results to Excel...")
            logger.debug(f"DataFrame head:\n{df.head()}")

            # Flatten lists (skills, occupations) to comma-separated strings for easier viewing
            df["skills"] = df["skills"].apply(lambda x: ", ".join(x))
            df["occupations"] = df["occupations"].apply(lambda x: ", ".join(x))
            logger.debug(f"Flattened columns - sample:\n{df[['id', 'title', 'location', 'skills']].head()}")
            
            # Save first 50 entries to Excel
            output_path = os.path.join(output_dir, "first_50_jobs.xlsx")
            df.head(50).to_excel(output_path, index=False)
            logger.info(f"Saved first 50 entries to: {output_path}")
        
        return llm_results
        
    except KeyError as e:
        logger.error(f"Missing expected key in source data: {e}")
        raise
    except Exception as e:
        logger.error(f"Error in recommend_jobs: {e}", exc_info=True)
        raise