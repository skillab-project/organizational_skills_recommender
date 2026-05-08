"""
Skills Gap Analysis Module

This module provides functionality for analyzing skills gaps between job advertisements
and sector averages by comparing skill distributions and identifying differences.
"""

import pandas as pd
import numpy as np
import os
import glob
from typing import Tuple, Dict, List, Optional, Union
from sklearn.preprocessing import Normalizer
import warnings
warnings.filterwarnings('ignore')


class SkillsGapAnalyzer:
    """
    A class for analyzing skills gaps between job ads and sector averages.
    """
    
    def __init__(self):
        self.merged_df = None
        self.aggregated_df = None
        self.my_ad_df = None
        self.sorted_my_ad_df = None
        self.renamed_sorted_normalized_df = None
        self.loaded_files = None
        
    def load_filtered_jobs_files(self,
        file_types: Union[str, List[str], Dict[str, Union[int, List[int], str]]], 
        levels: Union[int, List[int], str] = None,
        file_category: str = "level",
        data_dir: str = "Data/filtered_jobs"
    ) -> Dict[str, pd.DataFrame]:
        """
        Load files from the Data/filtered_jobs/ directory based on type and level specifications.
        
        Parameters:
        -----------
        file_types : str, list of str, or dict
            The file type(s) to load. Can be:
            - str: single type (e.g., "K")
            - list of str: multiple types with same levels (e.g., ["K", "S"])
            - dict: types with specific levels for each (e.g., {"K": [1, 2], "S": 3, "T": "all"})
        levels : int, list of int, or str, optional
            The level(s) to load when file_types is str or list. Can be:
            - int: single level (e.g., 1)
            - list of int: multiple levels (e.g., [1, 2, 3])  
            - str: "all" to load all levels
            - None: when file_category is not "level" or when using dict format for file_types
        file_category : str, default "level"
            Category of files to load:
            - "level": Load level-specific files (Kariera_SD_Skills_Table_Level_{TYPE}_{LEVEL}.xlsx)
            - "whole": Load whole table files (Whole_table_HCV_Kariera_SD_{TYPE}.xlsx)
            - "filtered": Load filtered jobs files (Filtered_jobs_Kariera_SD_HCV_{TYPE}.xlsx)
        data_dir : str, default "Data/filtered_jobs"
            Directory path containing the files
            
        Returns:
        --------
        dict
            Dictionary with keys as descriptive names and values as pandas DataFrames
            
        Examples:
        ---------
        # Load level 1 files for types K and S
        dfs = analyzer.load_filtered_jobs_files(["K", "S"], levels=1)
        
        # Load different levels for each type
        dfs = analyzer.load_filtered_jobs_files({"K": [1, 2], "S": 3, "T": "all"})
        
        # Load whole table files for all types
        dfs = analyzer.load_filtered_jobs_files(["K", "S", "T"], file_category="whole")
        """
        
        # Check if directory exists
        if not os.path.exists(data_dir):
            raise FileNotFoundError(f"Directory '{data_dir}' not found")
        
        # Validate file category
        valid_categories = ["level", "whole", "filtered"]
        if file_category not in valid_categories:
            raise ValueError(f"Invalid file category '{file_category}'. Must be one of {valid_categories}")
        
        # Parse file_types and levels into a standardized format
        type_level_mapping = {}
        
        if isinstance(file_types, dict):
            # Dictionary format: {"K": [1, 2], "S": 3, "T": "all"}
            for file_type, type_levels in file_types.items():
                if file_type not in ["K", "S", "T"]:
                    raise ValueError(f"Invalid file type '{file_type}'. Must be one of ['K', 'S', 'T']")
                type_level_mapping[file_type] = type_levels
        else:
            # Backward compatibility: file_types as str or list
            if isinstance(file_types, str):
                file_types = [file_types]
            
            # Validate file types
            for file_type in file_types:
                if file_type not in ["K", "S", "T"]:
                    raise ValueError(f"Invalid file type '{file_type}'. Must be one of ['K', 'S', 'T']")
            
            # Apply the same levels to all file types
            for file_type in file_types:
                type_level_mapping[file_type] = levels
        
        loaded_files = {}
        
        for file_type, type_levels in type_level_mapping.items():
            if file_category == "level":
                if type_levels is None:
                    raise ValueError(f"levels parameter is required for file type '{file_type}' when file_category is 'level'")
                
                # Normalize levels for this file type
                if isinstance(type_levels, int):
                    levels_to_load = [type_levels]
                elif isinstance(type_levels, list):
                    levels_to_load = type_levels
                elif type_levels == "all":
                    # Find all available levels for this type
                    pattern = os.path.join(data_dir, f"Kariera_SD_Skills_Table_Level_{file_type}_*.xlsx")
                    available_files = glob.glob(pattern)
                    available_levels = []
                    for file_path in available_files:
                        filename = os.path.basename(file_path)
                        # Extract level number from filename
                        try:
                            level = int(filename.split('_')[-1].replace('.xlsx', ''))
                            available_levels.append(level)
                        except ValueError:
                            continue
                    levels_to_load = sorted(available_levels)
                else:
                    raise ValueError(f"Invalid levels specification for type '{file_type}': {type_levels}")
                
                # Load each level file for this type
                for level in levels_to_load:
                    filename = f"Kariera_SD_Skills_Table_Level_{file_type}_{level}.xlsx"
                    file_path = os.path.join(data_dir, filename)
                    
                    if os.path.exists(file_path):
                        try:
                            df = pd.read_excel(file_path)
                            key = f"{file_type}_level_{level}"
                            loaded_files[key] = df
                            print(f"✓ Loaded {filename}: {df.shape[0]} rows, {df.shape[1]} columns")
                        except Exception as e:
                            print(f"✗ Error loading {filename}: {e}")
                    else:
                        print(f"✗ File not found: {filename}")
            
            elif file_category == "whole":
                filename = f"Whole_table_HCV_Kariera_SD_{file_type}.xlsx"
                file_path = os.path.join(data_dir, filename)
                
                if os.path.exists(file_path):
                    try:
                        df = pd.read_excel(file_path)
                        key = f"{file_type}_whole_table"
                        loaded_files[key] = df
                        print(f"✓ Loaded {filename}: {df.shape[0]} rows, {df.shape[1]} columns")
                    except Exception as e:
                        print(f"✗ Error loading {filename}: {e}")
                else:
                    print(f"✗ File not found: {filename}")
            
            elif file_category == "filtered":
                filename = f"Filtered_jobs_Kariera_SD_HCV_{file_type}.xlsx"
                file_path = os.path.join(data_dir, filename)
                
                if os.path.exists(file_path):
                    try:
                        df = pd.read_excel(file_path)
                        key = f"{file_type}_filtered_jobs"
                        loaded_files[key] = df
                        print(f"✓ Loaded {filename}: {df.shape[0]} rows, {df.shape[1]} columns")
                    except Exception as e:
                        print(f"✗ Error loading {filename}: {e}")
                else:
                    print(f"✗ File not found: {filename}")
        
        if not loaded_files:
            print("⚠ No files were loaded. Please check your parameters and file availability.")
        else:
            print(f"\n📊 Summary: Successfully loaded {len(loaded_files)} file(s)")
            
        # Store loaded files in the analyzer
        self.loaded_files = loaded_files
        return loaded_files
    
    def load_merged_data(self, csv_path: str) -> pd.DataFrame:
        """
        Load merged skills data from CSV file.
        
        Args:
            csv_path (str): Path to the CSV file containing merged skills data
            
        Returns:
            pd.DataFrame: Loaded merged skills data
        """
        try:
            self.merged_df = pd.read_csv(csv_path, encoding='utf-8')
            print(f"Merged data loaded successfully. Shape: {self.merged_df.shape}")
            print(f"Number of columns: {len(self.merged_df.columns)}")
            return self.merged_df
        except Exception as e:
            print(f"Error loading data: {e}")
            return None
    
    def aggregate_skills_data(self, merged_df: pd.DataFrame = None) -> pd.DataFrame:
        """
        Sum all skills columns across job postings to get aggregated skills data.
        
        Args:
            merged_df (pd.DataFrame, optional): DataFrame to aggregate. If None, uses self.merged_df
            
        Returns:
            pd.DataFrame: Aggregated skills data with one row containing sums
        """
        # Use provided DataFrame or fall back to self.merged_df
        if merged_df is None:
            merged_df = self.merged_df
            
        if merged_df is None:
            print("No merged data available. Please load data first or provide merged_df parameter.")
            return None
            
        # Sum all skills columns (excluding first column which is typically an ID)
        aggregated_df = pd.DataFrame(
            [merged_df.iloc[:, 1:].sum()], 
            columns=merged_df.columns[1:]
        )
        
        print(f"Skills aggregated. Shape: {aggregated_df.shape}")
        
        # Store in instance variable for backward compatibility
        self.aggregated_df = aggregated_df
        return aggregated_df
    
    def load_esco_mapping(self, geo_file_path: str = "../Data/geo.xlsx") -> Dict[str, str]:
        """
        Load ESCO mapping from geo.xlsx file to map URIs to preferred labels.
        
        Args:
            geo_file_path (str): Path to the geo.xlsx file
            
        Returns:
            Dict[str, str]: Mapping from conceptUri to preferredLabel
        """
        try:
            # Load the labels data
            labels_df = pd.read_excel(geo_file_path, sheet_name="Sheet1", engine='openpyxl')
            
            # Create mapping from ESCO URI to skill name
            esco_mapping = dict(zip(labels_df['conceptUri'], labels_df['preferredLabel']))
            
            print(f"✅ ESCO mapping loaded successfully!")
            print(f"   Total mappings: {len(esco_mapping)}")
            
            return esco_mapping
            
        except Exception as e:
            print(f"⚠️ Could not load ESCO mapping from {geo_file_path}: {e}")
            print("   Proceeding without ESCO mapping - column names will remain as URIs")
            return {}
    
    def normalize_and_sort_data(self, df: pd.DataFrame, name: str = "data", 
                               use_esco_mapping: bool = True, 
                               geo_file_path: str = "Data/geo.xlsx") -> pd.DataFrame:
        """
        Normalize data using sklearn Normalizer (L1 norm), rename columns using ESCO mapping, 
        and sort by values in descending order.
        This normalizes each row so that the sum of absolute values equals 1.
        
        Args:
            df (pd.DataFrame): Input dataframe to normalize and sort
            name (str): Name for logging purposes
            use_esco_mapping (bool): Whether to use ESCO mapping for column renaming
            geo_file_path (str): Path to the geo.xlsx file for ESCO mapping
            
        Returns:
            pd.DataFrame: Normalized, renamed, and sorted dataframe
        """
        # Using sklearn Normalizer (normalizes each row with L1 norm)
        normalizer = Normalizer(norm='l1')
        normalized_df = pd.DataFrame(
            normalizer.fit_transform(df), 
            columns=df.columns,
            index=df.index
        )
        
        # Rename columns using ESCO mapping before sorting
        if use_esco_mapping:
            esco_mapping = self.load_esco_mapping(geo_file_path)
            if esco_mapping:
                # Rename columns that have mappings, keep original names for others
                # column_mapping = {}
                # for col in normalized_df.columns:
                #     if col in esco_mapping:
                #         column_mapping[col] = esco_mapping[col]
                #     else:
                #         column_mapping[col] = col  # Keep original name
                
                # Any columns not in the mapping will keep their original names
                normalized_df = normalized_df.rename(columns=lambda x: esco_mapping.get(x, x))
                # normalized_df = normalized_df.rename(columns=column_mapping)
                # renamed_count = len([col for col in df.columns if col in esco_mapping])
                # print(f"   Renamed {renamed_count} columns using ESCO mapping")
        
                # I want to merge repeated columns and keep the meam value
          
                # More concise method
                normalized_df = normalized_df.groupby(level=0, axis=1).mean()

                # Verify no duplicates remain
                print("New shape:", normalized_df.shape)
                print("Remaining duplicates:", normalized_df.columns[normalized_df.columns.duplicated()])
                
        # Sort columns by values in descending order
        sorted_columns = normalized_df.iloc[0].sort_values(ascending=False).index
        sorted_df = normalized_df[sorted_columns]
        
        print(f"{name} normalized with sklearn L1 normalizer and sorted. Top 5 skills:")
        for i, (skill, value) in enumerate(sorted_df.iloc[0].head().items()):
            print(f"  {i+1}. {skill}: {value:.4f}")
            
        return sorted_df
    
    def process_skills_data(self, merged_df: pd.DataFrame = None, 
                           name: str = "data", 
                           use_esco_mapping: bool = True, 
                           geo_file_path: str = "../Data/geo.xlsx") -> pd.DataFrame:
        """
        Process skills data by aggregating and then normalizing with ESCO mapping.
        This wraps steps 1 and 2: aggregate_skills_data + normalize_and_sort_data.
        
        Args:
            merged_df (pd.DataFrame, optional): DataFrame to process. If None, uses self.merged_df
            name (str): Name for logging purposes (e.g., "Company", "Competition")
            use_esco_mapping (bool): Whether to use ESCO mapping for column renaming
            geo_file_path (str): Path to the geo.xlsx file for ESCO mapping
            
        Returns:
            pd.DataFrame: Processed skills data (aggregated, normalized, renamed, and sorted)
        """
        print(f"🔄 Processing {name} skills data...")
        
        # Step 1: Aggregate skills data
        print(f"   Step 1: Aggregating {name} skills data...")
        aggregated_df = self.aggregate_skills_data(merged_df)
        
        if aggregated_df is None:
            print(f"   ❌ Failed to aggregate {name} data")
            return None
        
        # Step 2: Normalize and sort with ESCO mapping
        print(f"   Step 2: Normalizing and sorting {name} data with ESCO mapping...")
        processed_df = self.normalize_and_sort_data(
            aggregated_df, 
            name, 
            use_esco_mapping=use_esco_mapping, 
            geo_file_path=geo_file_path
        )
        
        print(f"✅ {name} skills data processed successfully!")
        print(f"   Final shape: {processed_df.shape}")
        
        return processed_df
    
    def process_sector_data(self) -> pd.DataFrame:
        """
        Process sector data (aggregated data) by normalizing and sorting.
        
        Returns:
            pd.DataFrame: Processed sector data
        """
        if self.aggregated_df is None:
            print("No aggregated data available. Please aggregate data first.")
            return None
            
        self.renamed_sorted_normalized_df = self.normalize_and_sort_data(
            self.aggregated_df, "Sector average"
        )
        
        return self.renamed_sorted_normalized_df
    
    def compare_skills(self, sorted_my_ad_df: pd.DataFrame = None, 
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
        # Use provided DataFrames or fall back to instance variables
        if sorted_my_ad_df is None:
            sorted_my_ad_df = self.sorted_my_ad_df
        if renamed_sorted_normalized_df is None:
            renamed_sorted_normalized_df = self.renamed_sorted_normalized_df
            
        if sorted_my_ad_df is None or renamed_sorted_normalized_df is None:
            print("Both job ad and sector data must be processed first.")
            return None
        
        # Find common skills - well represented
        common_columns = sorted_my_ad_df.columns[0:n_skills].intersection(renamed_sorted_normalized_df.columns[0:n_skills])
        print("Common skills:", common_columns)
        
        # Find columns unique to my company
        only_in_my_company = sorted_my_ad_df.columns[0:n_skills].difference(renamed_sorted_normalized_df.columns[0:n_skills])
        print("\nSkills only in my job ad:", only_in_my_company)
        
        # Find columns unique to the sector - missing in my company
        only_in_sector = renamed_sorted_normalized_df.columns[0:n_skills].difference(sorted_my_ad_df.columns[0:n_skills])
        print("\nMissing skills (only in sector):", only_in_sector)
        
        # Create results dictionary
        results = {}
        
        # For common skills, calculate and sort by probability difference
        if len(common_columns) > 0:  # Only create DataFrame if there are common skills
            common_skills_diff = pd.DataFrame()
            common_skills_diff['skill'] = common_columns
            common_skills_diff['my_ad_prob'] = sorted_my_ad_df.iloc[0, 0:n_skills][common_columns].values
            common_skills_diff['sector_prob'] = renamed_sorted_normalized_df.iloc[0, 0:n_skills][common_columns].values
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
            only_ad_df['my_ad_prob'] = sorted_my_ad_df.iloc[0][only_in_my_company].values
            only_ad_df = only_ad_df.sort_values('my_ad_prob', ascending=False)
            results['only_in_ad'] = only_ad_df
        else:
            results['only_in_ad'] = pd.DataFrame()
        
        # Skills only in sector (missing skills)
        if len(only_in_sector) > 0:
            only_sector_df = pd.DataFrame()
            only_sector_df['skill'] = only_in_sector
            only_sector_df['sector_prob'] = renamed_sorted_normalized_df.iloc[0][only_in_sector].values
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
    
    def get_top_skills_data(self, n_skills: int = 10) -> Dict[str, np.ndarray]:
        """
        Get top n skills data for visualization purposes.
        
        Args:
            n_skills (int): Number of top skills to return
            
        Returns:
            Dict containing skills names and values for both datasets
        """
        if self.sorted_my_ad_df is None or self.renamed_sorted_normalized_df is None:
            print("Both job ad and sector data must be processed first.")
            return None
            
        # Get union of top skills from both datasets
        ad_skills = self.sorted_my_ad_df.columns[:n_skills]
        sector_skills = self.renamed_sorted_normalized_df.columns[:n_skills]
        all_skills = list(set(ad_skills).union(sector_skills))
        
        # Get values for all skills (fill missing with 0)
        ad_values = []
        sector_values = []
        
        for skill in all_skills:
            ad_val = self.sorted_my_ad_df[skill].iloc[0] if skill in self.sorted_my_ad_df.columns else 0
            sector_val = self.renamed_sorted_normalized_df[skill].iloc[0] if skill in self.renamed_sorted_normalized_df.columns else 0
            ad_values.append(ad_val)
            sector_values.append(sector_val)
        
        return {
            'skills': all_skills,
            'ad_values': np.array(ad_values),
            'sector_values': np.array(sector_values)
        }
    
    def get_analysis_summary(self, n_skills: int = 10) -> Dict:
        """
        Get a comprehensive summary of the skills gap analysis.
        
        Returns:
            Dict: Summary statistics and key findings
        """
        if self.sorted_my_ad_df is None or self.renamed_sorted_normalized_df is None:
            return {"error": "No processed data available for analysis"}
        
        comparison = self.compare_skills(n_skills=n_skills)
        
        return {
            'total_skills_analyzed': len(self.aggregated_df.columns) if self.aggregated_df is not None else 0,
            'job_ad_top_skills': self.sorted_my_ad_df.columns[:5].tolist(),
            'sector_top_skills': self.renamed_sorted_normalized_df.columns[:5].tolist(),
            'common_skills_count': len(comparison['common']) if comparison else 0,
            'unique_ad_skills_count': len(comparison['only_in_ad']) if comparison else 0,
            'unique_sector_skills_count': len(comparison['only_in_sector']) if comparison else 0,
            'comparison_data': comparison
        }
    
    def merge_loaded_files(self, merge_method: str = "concat", 
                          id_column: int = 0) -> pd.DataFrame:
        """
        Merge the loaded files into a single DataFrame for skills analysis.
        
        Args:
            merge_method (str): Method to merge files ('concat', 'outer_join', or 'advanced_concat')
            id_column (int): Column index to use as ID for merging (default: 0)
            
        Returns:
            pd.DataFrame: Merged DataFrame ready for skills analysis
        """
        if self.loaded_files is None or len(self.loaded_files) == 0:
            print("No files have been loaded. Please use load_filtered_jobs_files() first.")
            return None
        
        print(f"🔄 Merging {len(self.loaded_files)} loaded files...")
        
        if merge_method == "concat":
            # Simple concatenation of all DataFrames
            dataframes = list(self.loaded_files.values())
            merged_df = pd.concat(dataframes, ignore_index=True)
            
        elif merge_method == "advanced_concat":
            # Use the sophisticated concat method with outer joins and suffix handling
            dataframes = list(self.loaded_files.values())
            merged_df = self.concat(dataframes)
            return merged_df  # concat method already stores the result
            
        elif merge_method == "outer_join":
            # Merge with outer join on the ID column (similar to the jobs_file_merger approach)
            dataframes = list(self.loaded_files.values())
            if len(dataframes) == 0:
                return None
                
            # Start with first dataframe
            result = dataframes[0].copy()
            
            for i, df in enumerate(dataframes[1:], 1):
                try:
                    # Merge with conflict resolution
                    result = pd.merge(
                        result, 
                        df,
                        on=result.columns[id_column],
                        validate="one_to_one",
                        how='outer',
                        suffixes=(f'_1', f'_{i+1}')
                    )
                except Exception as e:
                    print(f"⚠️ Warning: Could not merge dataframe {i+1}: {e}")
                    # If merge fails, concatenate instead
                    result = pd.concat([result, df], ignore_index=True)
            
            merged_df = result.fillna(0)
        else:
            raise ValueError(f"Invalid merge_method '{merge_method}'. Use 'concat', 'outer_join', or 'advanced_concat'")
        
        # Store the merged data
        self.merged_df = merged_df
        
        print(f"✅ Files merged successfully!")
        print(f"   Final shape: {merged_df.shape}")
        print(f"   Number of NaN values: {merged_df.isnull().sum().sum()}")
        
        return merged_df

    def concat(self, merged_df_raw):
        """
        Concatenate all levels using outer joins. 
        "outer" uses union of keys from both dataframes. 
        If a dataframe does not have a given entry in the column used to merge, then it adds a NAN value.
        validate="one_to_one" raises an error if there are more than repeated entries on the column that we want to merge in a dataset
        Suffixes avoid having columns with the same header
        
        Args:
            merged_df_raw (list): List of DataFrames to merge
            
        Returns:
            pd.DataFrame: Merged DataFrame with outer joins and proper suffixes
        """
        if not merged_df_raw or len(merged_df_raw) == 0:
            print("⚠️ No DataFrames provided for concatenation")
            return None
            
        if len(merged_df_raw) == 1:
            print("✅ Only one DataFrame provided, returning as is")
            return merged_df_raw[0]
        
        print(f"🔄 Concatenating {len(merged_df_raw)} DataFrames using outer joins...")
        
        # Create suffixes for each merge operation
        suffix = np.arange(2 * len(merged_df_raw))
        merged_df = merged_df_raw[0].copy()
        
        for i, df in enumerate(merged_df_raw[1:]):
            try:
                # Group rows by the matching column. We merge on the 1st column
                merged_df = pd.merge(
                    merged_df, 
                    df, 
                    on=merged_df.columns[0], 
                    how='outer',  
                    validate="one_to_one",  
                    suffixes=[f"_{suffix[2*i]}", f"_{suffix[2*i+1]}"]
                )
                print(f"   ✓ Merged DataFrame {i+1}, shape: {merged_df.shape}")
            except Exception as e:
                print(f"   ⚠️ Error merging DataFrame {i+1}: {e}")
                # If strict merge fails, try without validation
                try:
                    merged_df = pd.merge(
                        merged_df, 
                        df, 
                        on=merged_df.columns[0], 
                        how='outer',  
                        suffixes=[f"_{suffix[2*i]}", f"_{suffix[2*i+1]}"]
                    )
                    print(f"   ✓ Merged DataFrame {i+1} (without validation), shape: {merged_df.shape}")
                except Exception as e2:
                    print(f"   ✗ Failed to merge DataFrame {i+1}: {e2}")
                    continue
        
        # Replace all NAN values with 0. We obtain NAN values for entries in the column used to be merged that are not common to both datasets
        merged_df = merged_df.fillna(0)
        
        print(f"✅ Concatenation completed! Final shape: {merged_df.shape}")
        print(f"   Number of NaN values after fillna(0): {merged_df.isnull().sum().sum()}")
        
        # Store the concatenated data
        self.merged_df = merged_df
        return merged_df


def create_sample_skills_data(skills_list: List[str], filename: str) -> pd.DataFrame:
    """
    Create sample skills data for testing purposes.
    
    Args:
        skills_list (List[str]): List of skill names
        filename (str): Filename to save the data
        
    Returns:
        pd.DataFrame: Sample skills dataframe
    """
    # Create sample data with random values
    np.random.seed(42)  # For reproducibility
    n_skills = len(skills_list)
    sample_data = np.random.exponential(scale=2, size=n_skills)
    
    df = pd.DataFrame([sample_data], columns=skills_list)
    df.to_csv(filename, index=False)
    
    print(f"Sample skills data created: {filename}")
    return df


# Default skills for Computer Programming and Consultancy sector
DEFAULT_SKILLS = [
    "communication, collaboration and creativity",
    "management and administration", 
    "business and administration",
    "social and communication skills and competences",
    "information and communication technologies (icts)",
    "business, administration and law",
    "self-management skills and competences",
    "lead others",
    "leading others",
    "thinking skills and competences",
    "working with computers",
    "management skills",
    "supporting others",
    "collaborating in teams and networks",
    "generic programmes and qualifications"
] 