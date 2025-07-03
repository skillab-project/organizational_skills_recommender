from os import listdir
from os.path import isfile, join


class jobs_file_merger:
    
    def __init__(self, path, filename):
        self.path = path
        self.filename = filename

    def load_data(self):

        # Get lis with filenames
        filename_list = sorted([f for f in listdir(self.path) if isfile(join(self.path, f)) and self.filename in f and "$" not in f])
        # # L_files = sorted([f for f in listdir("Data/Kariera_Software_Developer_Case/L") if isfile(join("Data/Kariera_Software_Developer_Case/L", f)) and "$" not in f])
        # S_files = sorted([f for f in listdir(path) if isfile(join("Data/filtered_jobs", f)) and "Whole_table_HCV_Kariera_SD_S" in f and "$" not in f])
        # T_files = sorted([f for f in listdir("Data/filtered_jobs") if isfile(join("Data/filtered_jobs", f)) and "Whole_table_HCV_Kariera_SD_T" in f and "$" not in f])
        print(filename_list)

        # Load files 
        k=0
        dataframe=[]
        for i in range(len(filename_list)):
            df = pd.read_excel(self.path+"/"+filename_list[i], sheet_name=None, engine='openpyxl')["Sheet1"]
            k+= len(df.columns)-1
            dataframe.append(df)# Keep 1st sheet only

        return dataframe, k

    @staticmethod
    def concat_jobs(jobs_df_list, id_column=0):
        """
        Concatenate job postings
        """
        # Start with first dataframe
        result = jobs_df_list[0]
        
        for df in jobs_df_list[1:]:
            # Merge with conflict resolution
            result = pd.merge(
                result, 
                df,
                on=result.columns[id_column],
                validate="one_to_one",
                how='outer',
                suffixes=('_1', '_2')
            )

        result = result.fillna(0)

        print("Number of NAN values = ", result.isnull().values.any())
        print('Data shape = ', result.shape)

        return result




###############################################################################
"""
Jobs GAP Analysis Module

This module provides functionality for analyzing job market gaps by comparing
occupation distributions between company data and sector competition data.
"""

import pandas as pd
import numpy as np
import cv2
from typing import Tuple, List, Optional
import warnings
warnings.filterwarnings('ignore')


class JobsGapAnalyzer:
    """
    A class for analyzing job market gaps and occupation distributions.
    """
    
    def __init__(self):
        self.data = None
        self.my_company_df = None
        self.competition_by_sector_df = None
        self.my_sector = None
        
    def load_data(self, csv_path: str) -> pd.DataFrame:
        """
        Load job data from CSV file.
        
        Args:
            csv_path (str): Path to the CSV file containing job data
            
        Returns:
            pd.DataFrame: Loaded job data
        """
        try:
            self.data = pd.read_csv(csv_path, encoding='utf-8')
            print(f"Data loaded successfully. Shape: {self.data.shape}")
            for column in self.data.columns:
                self.data[column] = self.data[column].apply(self.smart_title)
            return self.data
        except Exception as e:
            print(f"Error loading data: {e}")
            return None
    
    def preprocessing(self):
        self.data = self.data.dropna()
        self.data = self.data.replace("[.']+", "", regex=True)
        self.data = self.data[self.data['source_id'] != 0.0] ##remove zero entries in the source_id
        self.data['sectors'] = self.data['sectors'].apply(self.smart_title)
        self.data['occupations'] = self.data['occupations'].apply(self.smart_title)
        return self.data

    #Make every word upper case to avoid duplicates
    # @staticmethod
    def smart_title(self,text):
        if isinstance(text, str):  # Check if the value is a string
            words = text.split()
            # Only title() a word if it's not already all uppercase
            capitalized_words = [w if w.isupper() else w.title() for w in words]
            return ' '.join(capitalized_words)
        return text

    def filter_by_sector(self, sector_name: str, occupation_labels: Optional[List[str]] = None) -> pd.DataFrame:
        """
        Filter jobs data by sector and optionally by occupation labels.
        
        Args:
            sector_name (str): Name of the sector to filter by
            occupation_labels (List[str], optional): List of occupation labels to filter by
            
        Returns:
            pd.DataFrame: Filtered data for the specified sector
        """
        if self.data is None:
            print("No data loaded. Please load data first.")
            return None
            
        self.my_sector = sector_name
        sector_df = self.data[self.data['sectors'] == sector_name].copy()
        
        if occupation_labels:
            # Convert occupation labels to lowercase for comparison
            occupation_labels_lower = [label.strip().lower() for label in occupation_labels]
            sector_df = sector_df[sector_df['occupations'].str.lower().isin(occupation_labels_lower)]
            
        print(f"Filtered data for sector '{sector_name}'. Shape: {sector_df.shape}")
        return sector_df
    
    def _sort_dataframe_by_occupation_frequency(self, df: pd.DataFrame, name: str, sort_ascending: bool = False) -> pd.DataFrame:
        """
        Helper method to sort a dataframe by occupation frequency
        
        Args:
            df (pd.DataFrame): DataFrame to sort
            name (str): Name for logging purposes
            sort_ascending (bool): Sort order
            
        Returns:
            pd.DataFrame: Sorted dataframe
        """
        if len(df) == 0:
            return df
        
        # Get the sorted order of occupations
        occupation_counts = df['occupations'].value_counts()
        
        if sort_ascending:
            occupation_order = occupation_counts.sort_values(ascending=True).index.tolist()
            sort_desc = "least to most frequent"
        else:
            occupation_order = occupation_counts.index.tolist()
            sort_desc = "most to least frequent"
        
        # Convert occupations to categorical with the desired order
        df_sorted = df.copy()
        df_sorted['occupations'] = pd.Categorical(
            df_sorted['occupations'], 
            categories=occupation_order, 
            ordered=True
        )
        
        # Sort the dataframe by the categorical column
        df_sorted = df_sorted.sort_values('occupations').reset_index(drop=True)
        
        print(f"{name} data sorted by occupation frequency ({sort_desc}):")
        print(f"{name} occupation order: {occupation_order}")
        print(f"{name} occupation frequencies:")
        for occupation, count in occupation_counts.items():
            print(f"  {occupation}: {count}")
        
        return df_sorted

    def split_company_competition(self, sector_df: pd.DataFrame, company_size: int = 15, 
                                sort_data: bool = True, sort_ascending: bool = False) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Split sector data into company data and competition data.
        
        Args:
            sector_df (pd.DataFrame): Sector-filtered DataFrame
            company_size (int): Number of rows to assign to company data (default: 15)
            sort_data (bool): Whether to sort both datasets by occupation frequency (default: True)
            sort_ascending (bool): Sort order - False for most frequent first, True for least frequent first (default: False)
            
        Returns:
            Tuple[pd.DataFrame, pd.DataFrame]: Company data and competition data
        """
        self.my_company_df = sector_df.iloc[:company_size].copy()
        self.competition_by_sector_df = sector_df.iloc[company_size:].copy()
        
        # Sort both datasets by occupation frequency if requested
        if sort_data:
            self.my_company_df = self._sort_dataframe_by_occupation_frequency(
                self.my_company_df, "Company", sort_ascending
            )
            
            print()  # Add spacing between outputs
            
            self.competition_by_sector_df = self._sort_dataframe_by_occupation_frequency(
                self.competition_by_sector_df, "Competition", sort_ascending
            )
        
        print(f"\nFinal shapes:")
        print(f"Company data shape: {self.my_company_df.shape}")
        print(f"Competition data shape: {self.competition_by_sector_df.shape}")
        
        return self.my_company_df, self.competition_by_sector_df
    
    def get_occupation_distributions(self) -> Tuple[pd.Series, pd.Series]:
        """
        Get occupation value counts for both company and competition data.
        
        Returns:
            Tuple[pd.Series, pd.Series]: Company and competition occupation distributions
        """
        if self.my_company_df is None or self.competition_by_sector_df is None:
            print("Company and competition data not available. Please split data first.")
            return None, None
            
        my_company_occupations = self.my_company_df['occupations'].value_counts()
        competition_occupations = self.competition_by_sector_df['occupations'].value_counts()
        
        return my_company_occupations, competition_occupations
    
    def create_radar_data(self) -> dict:
        """
        Create data structure for radar plot visualization.
        
        Returns:
            dict: Data for radar plot containing occupations, company values, and competition values
        """
        my_company_occupations, competition_occupations = self.get_occupation_distributions()
        
        if my_company_occupations is None:
            return None
            
        # Get all unique occupations
        all_occupations = list(set(my_company_occupations.index).union(competition_occupations.index))
        
        # Get values for each occupation, filling with 0 if not present
        my_company_values = [my_company_occupations.get(occ, 0) for occ in all_occupations]
        competition_values = [competition_occupations.get(occ, 0) for occ in all_occupations]
        
        # Normalize the values to sum to 1
        my_company_values = np.array(my_company_values) / sum(my_company_values)
        competition_values = np.array(competition_values) / sum(competition_values)
        
        return {
            'occupations': all_occupations,
            'my_company_values': my_company_values,
            'competition_values': competition_values
        }
    
    def create_bubble_data(self, n_occupations: int = 7) -> pd.DataFrame:
        """
        Create data structure for bubble chart visualization.
        
        Args:
            n_occupations (int): Number of top occupations to include
            
        Returns:
            pd.DataFrame: Melted DataFrame for bubble chart
        """
        # Get all unique occupations from both datasets
        all_occupations = pd.concat([
            self.my_company_df['occupations'], 
            self.competition_by_sector_df['occupations']
        ]).unique()
        
        # Create counts for each occupation in both datasets
        hist1 = pd.Series(0, index=all_occupations, dtype=float)
        hist2 = pd.Series(0, index=all_occupations, dtype=float)
        
        # Fill in the actual counts and normalize
        hist1.update(self.my_company_df['occupations'].value_counts())
        hist2.update(self.competition_by_sector_df['occupations'].value_counts())
        
        # Normalize both distributions
        hist1 = hist1 / hist1.sum()
        hist2 = hist2 / hist2.sum()
        
        # Get the first n_occupations from both distributions
        my_company_occupations = hist1[:n_occupations]
        competition_occupations = hist2[:n_occupations]
        
        # Get occupation names
        occupation_names = all_occupations[:n_occupations]
        
        # Create a DataFrame for the bubble chart
        data = {
            'Occupation': occupation_names,
            'My Company': my_company_occupations,
            'Competition': competition_occupations
        }
        df = pd.DataFrame(data)
        
        # Melt the DataFrame for visualization
        df_melted = df.melt(id_vars='Occupation', var_name='Type', value_name='Value')
        
        return df_melted
    
    def create_treemap_data(self, n_occupations: int = 7) -> pd.DataFrame:
        """
        Create data structure for treemap visualization.
        
        Args:
            n_occupations (int): Number of top occupations to include
            
        Returns:
            pd.DataFrame: Filtered DataFrame for treemap
        """
        df_melted = self.create_bubble_data(n_occupations)
        
        # Filter out rows where Value is zero
        df_melted = df_melted[df_melted['Value'] > 0]
        
        return df_melted
    
    def create_combined_data(self) -> pd.DataFrame:
        """
        Create combined DataFrame with source labels for overlaid visualizations.
        
        Returns:
            pd.DataFrame: Combined DataFrame with source column
        """
        my_company_df_copy = self.my_company_df.copy()
        competition_df_copy = self.competition_by_sector_df.copy()
        
        my_company_df_copy['source'] = 'My Company'
        competition_df_copy['source'] = 'Competition'
        
        combined_df = pd.concat([my_company_df_copy, competition_df_copy])
        
        return combined_df
    
    def calculate_histogram_similarity(self) -> dict:
        """
        Calculate similarity metrics between company and competition occupation distributions.
        
        Returns:
            dict: Dictionary containing various similarity metrics
        """
        # Get all unique occupations from both datasets
        all_occupations = pd.concat([
            self.my_company_df['occupations'], 
            self.competition_by_sector_df['occupations']
        ]).unique()
        
        # Create counts for each occupation in both datasets
        hist1 = pd.Series(0, index=all_occupations, dtype=float)
        hist2 = pd.Series(0, index=all_occupations, dtype=float)
        
        # Fill in the actual counts
        hist1.update(self.my_company_df['occupations'].value_counts())
        hist2.update(self.competition_by_sector_df['occupations'].value_counts())
        
        # Convert to numpy arrays and ensure float32 type
        hist1 = hist1.to_numpy().astype(np.float32)
        hist2 = hist2.to_numpy().astype(np.float32)
        
        # Calculate similarity metrics using OpenCV
        correlation = cv2.compareHist(hist1, hist2, cv2.HISTCMP_CORREL)
        chi_squared = cv2.compareHist(hist1, hist2, cv2.HISTCMP_CHISQR)
        intersection = cv2.compareHist(hist1, hist2, cv2.HISTCMP_INTERSECT)
        bhattacharyya = cv2.compareHist(hist1, hist2, cv2.HISTCMP_BHATTACHARYYA)
        
        return {
            'histogram_size': len(all_occupations),
            'correlation': correlation,
            'chi_squared': chi_squared,
            'intersection': intersection,
            'bhattacharyya': bhattacharyya
        }
    
    def get_analysis_summary(self) -> dict:
        """
        Get a comprehensive summary of the jobs gap analysis.
        
        Returns:
            dict: Summary statistics and key findings
        """
        if self.my_company_df is None or self.competition_by_sector_df is None:
            return {"error": "No data available for analysis"}
        
        my_company_occupations, competition_occupations = self.get_occupation_distributions()
        similarity_metrics = self.calculate_histogram_similarity()
        
        # Find unique occupations
        company_unique = set(my_company_occupations.index) - set(competition_occupations.index)
        competition_unique = set(competition_occupations.index) - set(my_company_occupations.index)
        common_occupations = set(my_company_occupations.index) & set(competition_occupations.index)
        
        return {
            'sector': self.my_sector,
            'company_data_size': len(self.my_company_df),
            'competition_data_size': len(self.competition_by_sector_df),
            'total_unique_occupations': len(set(my_company_occupations.index) | set(competition_occupations.index)),
            'company_unique_occupations': len(company_unique),
            'competition_unique_occupations': len(competition_unique),
            'common_occupations': len(common_occupations),
            'top_company_occupations': my_company_occupations.head().to_dict(),
            'top_competition_occupations': competition_occupations.head().to_dict(),
            'similarity_metrics': similarity_metrics
        }

    def get_common_occupation_densities(self, max_occupations: int = 15):
        """
        Return a DataFrame with common occupations and their densities in company and competition data.
        """
        company_counts = self.my_company_df['occupations'].value_counts(normalize=True)
        competition_counts = self.competition_by_sector_df['occupations'].value_counts(normalize=True)
        common_occupations = list(set(company_counts.index) & set(competition_counts.index))
        if len(common_occupations) > max_occupations:
            # Optionally, select the most frequent in company data
            common_occupations = company_counts.loc[common_occupations].sort_values(ascending=False).head(max_occupations).index.tolist()
        company_density = company_counts[common_occupations]
        competition_density = competition_counts[common_occupations]
        density_diff = company_density - competition_density
        df = pd.DataFrame({
            'Occupation': common_occupations,
            'CompanyDensity': company_density.values,
            'CompetitionDensity': competition_density.values,
            'DensityDifference': density_diff.values
        })
        return df


def create_default_occupation_labels() -> List[str]:
    """
    Create a default list of occupation labels for Computer Programming and Consultancy sector.
    
    Returns:
        List[str]: List of occupation labels
    """
    return [
        "computer scientist",
        "computer vision engineer", 
        "data analyst",
        "data scientist",
        "embedded system designer",
        "enterprise architect", 
        "green ICT consultant",
        "ICT business analysis manager",
        "ICT business analyst",
        "ICT consultant",
        "artificial intelligence engineer",
        "ICT research consultant", 
        "ICT system analyst",
        "ICT system architect",
        "ICT system developer",
        "ICT system integration consultant",
        "integration engineer",
        "IT auditor",
        "user experience analyst", 
        "data engineer",
        "cloud engineer",
        "software analyst",
        "software architect", 
        "software developer",
        "user interface developer",
        "cloud architect",
        "cloud DevOps engineer",
        "cloud software developer",
        "IoT developer",
        "digital games developer",
        "search engine optimisation expert",
        "user interface designer",
        "web content manager",
        "web developer",
        "ICT application configurator",
        "ICT application developer",
        "industrial mobile devices software developer",
        "numerical tool and process control programmer",
        "cloud identity manager"
    ] 