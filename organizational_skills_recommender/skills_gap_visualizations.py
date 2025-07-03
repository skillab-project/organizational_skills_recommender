"""
Skills Gap Visualizations Module

This module provides visualization functions for skills gap analysis between 
job advertisements and sector averages.
"""

import matplotlib.pyplot as plt
import seaborn as sns
import plotly.graph_objects as go
import plotly.express as px
import numpy as np
import pandas as pd
from typing import Dict, Optional
import warnings
warnings.filterwarnings('ignore')

# Set style for better plots
plt.style.use('default')
sns.set_palette("husl")


class SkillsGapVisualizer:
    """
    A class for creating skills gap analysis visualizations.
    """
    def __init__(self):
        self.n_skills = 0

    def number_of_skills(self, competition_processed_df: pd.DataFrame, per_skills: float = 0.1) -> None:
        # Percentage of top skills to compare
        # Number of skills to compare 
        self.n_skills = int(competition_processed_df.shape[1]* per_skills)
        print(f"Number of skills to compare: {self.n_skills}")
        return self.n_skills
    
    @staticmethod
    def plot_skills_histogram(sorted_my_ad_df: pd.DataFrame,
                             renamed_sorted_normalized_df: pd.DataFrame,
                            n_skills: int = 10,
                             figsize: tuple = (12, 8)) -> None:
        """
        Plot histogram comparison of skills distributions.
        
        Args:
            sorted_my_ad_df (pd.DataFrame): Job ad skills data (normalized and sorted)
            renamed_sorted_normalized_df (pd.DataFrame): Sector average skills data (normalized and sorted)
            n_skills (int): Number of top skills to display
            figsize (tuple): Figure size for the plot
        """
        plt.figure(figsize=figsize)
        
        # Plot job ad distribution
        sns.histplot(
            x=sorted_my_ad_df.columns[:n_skills],
            weights=sorted_my_ad_df.iloc[0, :n_skills],
            color='blue',
            alpha=0.6,
            label='My Job Ad',
            stat='density'
        )
        
        # Plot sector average distribution
        sns.histplot(
            x=renamed_sorted_normalized_df.columns[:n_skills],
            weights=renamed_sorted_normalized_df.iloc[0, :n_skills],
            color='red',
            alpha=0.6,
            label='Sector Average',
            stat='density'
        )
        
        plt.xticks(rotation=90)
        plt.legend()
        plt.title(f'Top {n_skills} Skills Distribution: My Job Ad vs Sector Average')
        plt.xlabel('Skills')
        plt.ylabel('Density')
        plt.tight_layout()
        # Don't show the plot, let the calling function save it
    
    @staticmethod
    def create_skills_radar_plot(sorted_my_ad_df: pd.DataFrame,
                                renamed_sorted_normalized_df: pd.DataFrame,
                                n_skills: int = 7) -> None:
        """
        Create radar plot for skills comparison using Plotly.
        
        Args:
            sorted_my_ad_df (pd.DataFrame): Job ad skills data
            renamed_sorted_normalized_df (pd.DataFrame): Sector average skills data
            n_skills (int): Number of top skills to display
        """
        # Get top skills from both datasets
        sector_skills = renamed_sorted_normalized_df.columns[:n_skills]
        my_ad_skills = sorted_my_ad_df.columns[:n_skills]
        
        # Create union of skills for comparison
        skills = list(set(sector_skills).union(my_ad_skills))
        
        # Get values for common skills, fill missing with 0
        sector_values = []
        my_ad_values = []
        
        for skill in skills:
            sector_val = renamed_sorted_normalized_df[skill].iloc[0] if skill in renamed_sorted_normalized_df.columns else 0
            ad_val = sorted_my_ad_df[skill].iloc[0] if skill in sorted_my_ad_df.columns else 0
            sector_values.append(sector_val)
            my_ad_values.append(ad_val)
        
        # Normalize values
        sector_values = np.array(sector_values)
        my_ad_values = np.array(my_ad_values)
        
        if sector_values.sum() > 0:
            sector_values = sector_values / sector_values.sum()
        if my_ad_values.sum() > 0:
            my_ad_values = my_ad_values / my_ad_values.sum()
        
        # Create the radar plot
        fig = go.Figure()
        
        # Add sector average trace
        fig.add_trace(go.Scatterpolar(
            r=sector_values,
            theta=skills,
            fill='toself',
            name='Sector Average',
            line_color='red',
            opacity=0.6
        ))
        
        # Add job ad trace
        fig.add_trace(go.Scatterpolar(
            r=my_ad_values,
            theta=skills,
            fill='toself',
            name='My Job Ad',
            line_color='blue',
            opacity=0.6
        ))
        
        # Update layout
        fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, max(np.max(sector_values), np.max(my_ad_values))]
                )),
            showlegend=True,
            title='Skills Comparison: My Job Ad vs Sector Average (Radar Plot)',
            width=800,
            height=600
        )
        
        fig.show()
    
    @staticmethod
    def create_skills_bubble_chart(sorted_my_ad_df: pd.DataFrame,
                                  renamed_sorted_normalized_df: pd.DataFrame,
                                  n_skills: int = 7) -> None:
        """
        Create bubble chart for skills comparison using Plotly.
        
        Args:
            sorted_my_ad_df (pd.DataFrame): Job ad skills data
            renamed_sorted_normalized_df (pd.DataFrame): Sector average skills data
            n_skills (int): Number of top skills to display
        """
        # Get top skills from both datasets
        sector_skills = renamed_sorted_normalized_df.columns[:n_skills]
        my_ad_skills = sorted_my_ad_df.columns[:n_skills]
        
        # Create union of skills
        all_skills = list(set(sector_skills).union(my_ad_skills))
        
        # Prepare values
        sector_values = []
        my_ad_values = []
        
        for skill in all_skills:
            sector_val = renamed_sorted_normalized_df[skill].iloc[0] if skill in renamed_sorted_normalized_df.columns else 0
            ad_val = sorted_my_ad_df[skill].iloc[0] if skill in sorted_my_ad_df.columns else 0
            sector_values.append(sector_val)
            my_ad_values.append(ad_val)
        
        # Create DataFrame for bubble chart
        data = {
            'Skill': all_skills,
            'Sector Average': sector_values,
            'My Job Ad': my_ad_values
        }
        df = pd.DataFrame(data)
        
        # Melt for Plotly Express
        df_melted = df.melt(id_vars='Skill', var_name='Type', value_name='Value')
        
        # Create bubble chart
        fig = px.scatter(df_melted, x='Skill', y='Value', color='Type', size='Value',
                        title='Skills Comparison: My Job Ad vs Sector Average (Bubble Chart)',
                        hover_name='Skill', size_max=60)
        
        # Customize layout
        fig.update_layout(
            xaxis_tickangle=90,
            width=800,
            height=600
        )
        
        fig.show()
    
    @staticmethod
    def create_skills_treemap(renamed_sorted_normalized_df: pd.DataFrame, 
                             sorted_my_ad_df: pd.DataFrame, 
                             n_skills: int = 5) -> None:
        """
        Create a normalized treemap comparing skills from a job ad and sector average.
        
        Args:
            renamed_sorted_normalized_df (pd.DataFrame): Sector average skills data
            sorted_my_ad_df (pd.DataFrame): Job ad skills data
            n_skills (int): Number of top skills to compare from each dataset
        """
        # Get top skills from both distributions
        sector_skills = renamed_sorted_normalized_df.columns[:n_skills]
        my_ad_skills = sorted_my_ad_df.columns[:n_skills]
        
        # Create union of skills
        all_skills = list(set(sector_skills).union(my_ad_skills))
        
        # Initialize arrays for sector and job ad values with zeros
        sector_values = np.zeros(len(all_skills))
        my_ad_values = np.zeros(len(all_skills))
        
        # Fill in the sector values
        for i, skill in enumerate(all_skills):
            if skill in sector_skills:
                sector_values[i] = renamed_sorted_normalized_df[skill].iloc[0]
        
        # Fill in the job ad values
        for i, skill in enumerate(all_skills):
            if skill in my_ad_skills:
                my_ad_values[i] = sorted_my_ad_df[skill].iloc[0]
        
        # Normalize the values to sum to 1
        sector_values_normalized = sector_values / np.sum(sector_values) if np.sum(sector_values) > 0 else sector_values
        my_ad_values_normalized = my_ad_values / np.sum(my_ad_values) if np.sum(my_ad_values) > 0 else my_ad_values
        
        # Create DataFrame for treemap
        data = {
            'Skill': all_skills,
            'Sector Average': sector_values_normalized,
            'My Job Ad': my_ad_values_normalized
        }
        df = pd.DataFrame(data)
        
        # Melt the DataFrame for Plotly Express
        df_melted = df.melt(id_vars='Skill', var_name='Type', value_name='Value')
        
        # Filter out rows where Value is zero
        df_melted = df_melted[df_melted['Value'] > 0]
        
        # Check if DataFrame is empty after filtering
        if df_melted.empty:
            print("No skills with positive values to display in the treemap.")
            return None
        
        # Create treemap
        fig = px.treemap(df_melted, path=['Type', 'Skill'], values='Value',
                        title='Normalized Skills Comparison: My Job Ad vs Sector Average (Treemap)',
                        color='Value', color_continuous_scale='RdBu')
        
        fig.show()
    
    @staticmethod
    def plot_common_skills_comparison(comparison_data: Dict[str, pd.DataFrame]) -> None:
        """
        Plot bar chart showing differences for common skills.
        
        Args:
            comparison_data (Dict): Output from SkillsGapAnalyzer.compare_skills()
        """
        common_df = comparison_data.get('common', pd.DataFrame())
        
        if common_df.empty:
            print("No common skills found to plot.")
            return
        
        plt.figure(figsize=(12, 6))
        
        # Create color map for positive/negative differences
        colors = ['green' if x >= 0 else 'red' for x in common_df['difference']]
        
        bars = plt.bar(range(len(common_df)), common_df['difference'], color=colors, alpha=0.7)
        
        # Add value labels on bars
        for i, (bar, val) in enumerate(zip(bars, common_df['difference'])):
            plt.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.001 * np.sign(val),
                    f'{val:.3f}', ha='center', va='bottom' if val >= 0 else 'top', fontsize=9)
        
        plt.xticks(range(len(common_df)), common_df['skill'], rotation=90)
        plt.ylabel('Difference (My Job Ad - Sector Average)')
        plt.title('Common Skills: Weight Differences')
        plt.axhline(y=0, color='black', linestyle='--', alpha=0.5)
        plt.tight_layout()
        plt.show()
        
        # Print summary
        print("\nCommon skills sorted by difference:")
        for _, row in common_df.iterrows():
            print(f"{row['skill']}: Job Ad={row['my_ad_prob']:.4f}, Sector={row['sector_prob']:.4f}, Diff={row['difference']:.4f}")
    
    @staticmethod
    def plot_unique_skills(comparison_data: Dict[str, pd.DataFrame]) -> None:
        """
        Plot bar charts for skills unique to job ad and sector.
        
        Args:
            comparison_data (Dict): Output from SkillsGapAnalyzer.compare_skills()
        """
        only_ad_df = comparison_data.get('only_in_ad', pd.DataFrame())
        only_sector_df = comparison_data.get('only_in_sector', pd.DataFrame())
        
        fig, axes = plt.subplots(1, 2, figsize=(15, 6))
        
        # Skills only in job ad
        if not only_ad_df.empty:
            axes[0].bar(range(len(only_ad_df)), only_ad_df['my_ad_prob'], 
                       color='blue', alpha=0.6)
            axes[0].set_xticks(range(len(only_ad_df)))
            axes[0].set_xticklabels(only_ad_df['skill'], rotation=90)
            axes[0].set_ylabel('Probability')
            axes[0].set_title('Skills Only in My Job Ad')
            
            # Print values
            print("\nSkills only in my job ad:")
            for _, row in only_ad_df.iterrows():
                print(f"{row['skill']}: {row['my_ad_prob']:.4f}")
        else:
            axes[0].text(0.5, 0.5, 'No unique skills\nin job ad', 
                        ha='center', va='center', transform=axes[0].transAxes)
            axes[0].set_title('Skills Only in My Job Ad')
        
        # Skills only in sector
        if not only_sector_df.empty:
            axes[1].bar(range(len(only_sector_df)), only_sector_df['sector_prob'], 
                       color='green', alpha=0.7)
            axes[1].set_xticks(range(len(only_sector_df)))
            axes[1].set_xticklabels(only_sector_df['skill'], rotation=90)
            axes[1].set_ylabel('Weight')
            axes[1].set_title('Skills Only in Sector Average (Missing in Job Ad)')
            
            # Print values
            print("\nSkills only in sector (missing in job ad):")
            for _, row in only_sector_df.iterrows():
                print(f"{row['skill']}: {row['sector_prob']:.4f}")
        else:
            axes[1].text(0.5, 0.5, 'No unique skills\nin sector', 
                        ha='center', va='center', transform=axes[1].transAxes)
            axes[1].set_title('Skills Only in Sector Average')
        
        plt.tight_layout()
        plt.show()
    
    @staticmethod
    def plot_all_skills_comparison(sorted_my_ad_df: pd.DataFrame,
                                  renamed_sorted_normalized_df: pd.DataFrame,
                                  comparison_data: Dict[str, pd.DataFrame],
                                  n_skills: int = 7) -> None:
        """
        Create a comprehensive visualization showing all comparison plots.
        
        Args:
            sorted_my_ad_df (pd.DataFrame): Job ad skills data
            renamed_sorted_normalized_df (pd.DataFrame): Sector average skills data
            comparison_data (Dict): Output from SkillsGapAnalyzer.compare_skills()
            n_skills (int): Number of top skills for certain plots
        """
        print("="*80)
        print("COMPREHENSIVE SKILLS GAP ANALYSIS VISUALIZATION")
        print("="*80)
        
        # 1. Histogram
        print("\n1. Skills Distribution Histogram")
        SkillsGapVisualizer.plot_skills_histogram(sorted_my_ad_df, renamed_sorted_normalized_df, n_skills)
        
        # 2. Radar plot
        print("\n2. Skills Radar Plot")
        SkillsGapVisualizer.create_skills_radar_plot(sorted_my_ad_df, renamed_sorted_normalized_df, n_skills)
        
        # 3. Bubble chart
        print("\n3. Skills Bubble Chart")
        SkillsGapVisualizer.create_skills_bubble_chart(sorted_my_ad_df, renamed_sorted_normalized_df, n_skills)
        
        # 4. Treemap
        print("\n4. Skills Treemap")
        SkillsGapVisualizer.create_skills_treemap(renamed_sorted_normalized_df, sorted_my_ad_df, n_skills)
        
        # 5. Common skills comparison
        print("\n5. Common Skills Analysis")
        SkillsGapVisualizer.plot_common_skills_comparison(comparison_data)
        
        # 6. Skills probability differences
        print("\n6. Skills Probability Differences")
        SkillsGapVisualizer.plot_skills_weight_differences(comparison_data)
        
        # 7. Unique skills
        print("\n7. Unique Skills Analysis")
        SkillsGapVisualizer.plot_unique_skills(comparison_data)
        
        print("\n" + "="*80)
        print("SKILLS GAP ANALYSIS COMPLETE")
        print("="*80)

    @staticmethod
    def plot_skills_weight_differences(comparison_data: Dict[str, pd.DataFrame], 
                                           figsize: tuple = (12, 8)) -> None:
        """
        Plot skills probability differences for common skills with scatter overlays.
        
        Args:
            comparison_data (Dict[str, pd.DataFrame]): Dictionary containing comparison data from compare_skills()
            figsize (tuple): Figure size for the plot
        """
        if 'common' not in comparison_data or comparison_data['common'].empty:
            print("No common skills data available for plotting.")
            return
        
        common_skills_diff = comparison_data['common'].copy()
        
        # Create figure with larger size for better readability
        plt.figure(figsize=figsize)
        
        # Plot the differences as a histogram
        sns.barplot(
            data=common_skills_diff,
            x='skill',
            y='difference',
            color='blue',
            alpha=0.6
        )
        
        # Add points for the original probabilities
        plt.scatter(
            range(len(common_skills_diff)), 
            common_skills_diff['my_ad_prob'], 
            color='red', 
            label='My Job Ad', 
            alpha=0.7
        )
        plt.scatter(
            range(len(common_skills_diff)), 
            common_skills_diff['sector_prob'], 
            color='green', 
            label='Sector Average', 
            alpha=0.7
        )
        
        # Customize the plot
        plt.xticks(range(len(common_skills_diff)), common_skills_diff['skill'], rotation=90)
        plt.legend()
        plt.title('Skills Weight Differences for common skills: My Job Ad vs Sector Average')
        plt.xlabel('Skills')
        plt.ylabel('Weight Difference')
        plt.tight_layout()
        plt.show()


# Utility functions for data preparation
def prepare_skills_data_for_visualization(analyzer) -> tuple:
    """
    Prepare skills data from analyzer for visualization.
    
    Args:
        analyzer: SkillsGapAnalyzer instance with processed data
        
    Returns:
        tuple: (sorted_my_ad_df, renamed_sorted_normalized_df, comparison_data)
    """
    if analyzer.sorted_my_ad_df is None or analyzer.renamed_sorted_normalized_df is None:
        raise ValueError("Analyzer must have processed data. Run process_sector_data() and create_my_ad_data() first.")
    
    comparison_data = analyzer.compare_skills(n_skills=10)
    
    return analyzer.sorted_my_ad_df, analyzer.renamed_sorted_normalized_df, comparison_data


def print_skills_summary(comparison_data: Dict[str, pd.DataFrame], n_top: int = 5) -> None:
    """
    Print a summary of the skills comparison results.
    
    Args:
        comparison_data (Dict): Output from SkillsGapAnalyzer.compare_skills()
        n_top (int): Number of top skills to show in summary
    """
    print("\n" + "="*60)
    print("SKILLS GAP ANALYSIS SUMMARY")
    print("="*60)
    
    common_df = comparison_data.get('common', pd.DataFrame())
    only_ad_df = comparison_data.get('only_in_ad', pd.DataFrame())
    only_sector_df = comparison_data.get('only_in_sector', pd.DataFrame())
    
    print(f"📊 Total Common Skills: {len(common_df)}")
    print(f"🔵 Skills Only in Job Ad: {len(only_ad_df)}")
    print(f"🔴 Skills Only in Sector: {len(only_sector_df)}")
    
    if not common_df.empty:
        print(f"\n🔝 Top {min(n_top, len(common_df))} Common Skills (by difference):")
        for i, (_, row) in enumerate(common_df.head(n_top).iterrows(), 1):
            print(f"  {i}. {row['skill']}: {row['difference']:+.4f}")
    
    if not only_ad_df.empty:
        print(f"\n💼 Top {min(n_top, len(only_ad_df))} Job Ad Unique Skills:")
        for i, (_, row) in enumerate(only_ad_df.head(n_top).iterrows(), 1):
            print(f"  {i}. {row['skill']}: {row['my_ad_prob']:.4f}")
    
    if not only_sector_df.empty:
        print(f"\n🏭 Top {min(n_top, len(only_sector_df))} Sector Unique Skills (Gaps):")
        for i, (_, row) in enumerate(only_sector_df.head(n_top).iterrows(), 1):
            print(f"  {i}. {row['skill']}: {row['sector_prob']:.4f}")
    
    print("="*60) 