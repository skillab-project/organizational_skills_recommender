"""
Jobs GAP Analysis Visualization Module

This module provides visualization functions for analyzing job market gaps,
including radar plots, bubble charts, treemaps, and histogram comparisons.
"""

import matplotlib.pyplot as plt
import seaborn as sns
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import numpy as np
from typing import Optional, Dict, Any


class JobsGapVisualizer:
    """
    A class for creating visualizations for jobs gap analysis.
    """
    
    @staticmethod
    def plot_occupation_histogram(my_company_df: pd.DataFrame, 
                                competition_df: pd.DataFrame, 
                                sector_name: str,
                                figsize: tuple = (10, 6),
                                max_occupations: int = 15,
                                selection_method: str = 'both') -> None:
        """
        Plot histogram comparison of occupation distributions.
        
        Args:
            my_company_df (pd.DataFrame): Company data
            competition_df (pd.DataFrame): Competition data
            sector_name (str): Name of the sector
            figsize (tuple): Figure size for the plot
            max_occupations (int): Maximum number of occupations to display (default: 20)
            selection_method (str): How to select top occupations ('combined', 'competition', 'company')
        """
        # Determine top occupations based on selection_method
        n_occupations_to_show = []

        if selection_method == 'both':
            # print("Both method selected")
            occupation_counts_company = my_company_df['occupations'].value_counts()
            occupation_counts_competition = competition_df['occupations'].value_counts()

            # print(" lenght company: ", len(occupation_counts_company))
            # print(" lenght competition: ", len(occupation_counts_competition))

            n_occupations_to_show_company = min(len(occupation_counts_company), max_occupations)
            # print("n_occupations_to_show_company: ", n_occupations_to_show_company)
            n_occupations_to_show_competition = min(len(occupation_counts_competition), max_occupations)
            # print("n_occupations_to_show_competition: ", n_occupations_to_show_competition)

            top_occupations_company = occupation_counts_company.head(n_occupations_to_show_company).index.tolist()
            top_occupations_competition = occupation_counts_competition.head(n_occupations_to_show_competition).index.tolist()
            
            top_occupations = list(set(top_occupations_company).union(top_occupations_competition))
            # print("top_occupations: ", top_occupations)
        else:
            if selection_method == 'company':
                occupation_counts = my_company_df['occupations'].value_counts()
            elif selection_method == 'competition':
                occupation_counts = competition_df['occupations'].value_counts()
            else:  # 'combined'
                occupation_counts = pd.concat([
                    my_company_df['occupations'], 
                    competition_df['occupations']
                ]).value_counts()
            
            n_occupations_to_show = min(len(occupation_counts), max_occupations)
            top_occupations = occupation_counts.head(n_occupations_to_show).index.tolist()
        
        # Create a list of rows (as Series) that match the filter
        filtered_rows = [row for _, row in my_company_df.iterrows() if row['occupations'] in top_occupations]

        # Create a new DataFrame from the filtered rows
        my_company_df_filtered = pd.DataFrame(filtered_rows).reset_index(drop=True)

        # Filter dataframes to only include top occupations
        competition_df_filtered = pd.DataFrame(
            [row for _, row in competition_df.iterrows() if row['occupations'] in top_occupations]
        ).reset_index(drop=True)

        # print("lenght company: ", my_company_df_filtered)
        # print("lenght company: ", my_company_df)
        # print("lenght competition: ", len(competition_df_filtered)) 
        
        # print("comapny occupations: ", my_company_df_filtered['occupations'].value_counts())
        # print("competition occupations: ", competition_df_filtered['occupations'].value_counts())

        plt.figure(figsize=figsize)
        
        print(f"Showing top {n_occupations_to_show} occupations (selected by {selection_method} frequency)")
        
        sns.histplot(
            data=competition_df_filtered, 
            x='occupations', 
            stat='density',
            alpha=0.5,
            color='red',
            label='Competition'
        )

        sns.histplot(
            data=my_company_df_filtered, 
            x='occupations', 
            stat='density',
            alpha=0.5,
            color='blue',
            label='My Company'
        )

       
        

        plt.legend()
        plt.xticks(rotation=90)
        plt.title(f'{sector_name} - Density Distribution of Occupations (Top {n_occupations_to_show} by {selection_method})')
        plt.tight_layout()
        # Don't show the plot, let the calling function save it
    
    @staticmethod
    def create_radar_plot(radar_data: Dict[str, Any], 
                         title: str = "Occupation Distribution: My Company vs Competition") -> None:
        """
        Create radar plot for occupation comparison.
        
        Args:
            radar_data (Dict): Dictionary containing occupations, company values, and competition values
            title (str): Title for the plot
        """
        if radar_data is None:
            print("No radar data provided")
            return
            
        occupations = radar_data['occupations']
        my_company_values = radar_data['my_company_values']
        competition_values = radar_data['competition_values']
        
        # Create the radar plot
        fig = go.Figure()
        
        # Add my company trace
        fig.add_trace(go.Scatterpolar(
            r=my_company_values,
            theta=occupations,
            fill='toself',
            name='My Company',
            line_color='blue',
            opacity=0.5
        ))
        
        # Add competition trace
        fig.add_trace(go.Scatterpolar(
            r=competition_values,
            theta=occupations,
            fill='toself',
            name='Competition',
            line_color='red',
            opacity=0.5
        ))
        
        # Update layout
        fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, max(np.max(my_company_values), np.max(competition_values))]
                )),
            showlegend=True,
            title=title
        )
        
        # Return the figure (don't show it)
        return fig
    
    @staticmethod
    def create_bubble_chart(bubble_data: pd.DataFrame,
                           title: str = "Occupation Distribution: My Company vs Competition",
                           width: int = 800, height: int = 800) -> None:
        """
        Create bubble chart for occupation comparison.
        
        Args:
            bubble_data (pd.DataFrame): Melted DataFrame for bubble chart
            title (str): Title for the plot
            width (int): Plot width
            height (int): Plot height
        """
        # Create the bubble chart
        fig = px.scatter(bubble_data, x='Occupation', y='Value', color='Type', size='Value',
                        title=title, hover_name='Occupation', size_max=60)
        
        # Rotate x-axis labels to 90 degrees
        fig.update_layout(xaxis_tickangle=90)
        # Change the figure size 
        fig.update_layout(width=width, height=height)
        
        # Return the figure (don't show it)
        return fig
    
    @staticmethod
    def create_treemap(treemap_data: pd.DataFrame,
                      title: str = "Normalized Occupation Distribution: My Company vs Competition") -> None:
        """
        Create treemap for occupation comparison.
        
        Args:
            treemap_data (pd.DataFrame): Filtered DataFrame for treemap
            title (str): Title for the plot
        """
        if treemap_data.empty:
            print("No data with positive values to display in the treemap.")
            return
            
        # Create the treemap
        fig = px.treemap(treemap_data, path=['Type', 'Occupation'], values='Value',
                        title=title, color='Value', color_continuous_scale='RdBu')
        
        # Return the figure (don't show it)
        return fig
    
    @staticmethod
    def plot_combined_histogram(combined_df: pd.DataFrame,
                               figsize: tuple = (10, 6)) -> None:
        """
        Plot combined histogram with hue parameter.
        
        Args:
            combined_df (pd.DataFrame): Combined DataFrame with source column
            figsize (tuple): Figure size for the plot
        """
        plt.figure(figsize=figsize)
        sns.histplot(
            data=combined_df,
            x='occupations',
            hue='source',
            multiple="layer",  # "layer" for overlapping, "stack" for stacked
            alpha=0.5,
            stat='density',
            common_norm=False  # This ensures density sums to 1 for each hue level
        )
        plt.title('Distribution of Occupations by Group')
        plt.xticks(rotation=90)
        plt.tight_layout()
        # Don't show the plot, let the calling function save it
    
    @staticmethod
    def display_similarity_metrics(similarity_metrics: Dict[str, float]) -> None:
        """
        Display histogram similarity metrics in a formatted way.
        
        Args:
            similarity_metrics (Dict): Dictionary containing similarity metrics
        """
        print("="*60)
        print("HISTOGRAM SIMILARITY METRICS")
        print("="*60)
        print(f"Histogram size (Number of occupations): {similarity_metrics['histogram_size']}")
        print(f"Correlation (Range: [-1 to 1]): {similarity_metrics['correlation']:.6f}")
        print(f"Chi-Squared (Range: [0 to ∞], 0 means identical): {similarity_metrics['chi_squared']:.6f}")
        print(f"Intersection (Range: [0 to size], higher values = more overlap): {similarity_metrics['intersection']:.6f}")
        print(f"Bhattacharyya (Range: [0 to 1], 0 = identical, 1 = max diff): {similarity_metrics['bhattacharyya']:.6f}")
        print("="*60)
    
    @staticmethod
    def create_analysis_dashboard(analyzer, sector_name: str, n_occupations: int = 7) -> None:
        """
        Create a comprehensive dashboard with multiple visualizations.
        
        Args:
            analyzer: JobsGapAnalyzer instance with loaded data
            sector_name (str): Name of the sector being analyzed
            n_occupations (int): Number of top occupations to display
        """
        print(f"\n{'='*80}")
        print(f"JOBS GAP ANALYSIS DASHBOARD - {sector_name.upper()}")
        print(f"{'='*80}")
        
        # Get analysis summary
        summary = analyzer.get_analysis_summary()
        
        # Display summary statistics
        print(f"\nSUMMARY STATISTICS:")
        print(f"- Company data size: {summary['company_data_size']}")
        print(f"- Competition data size: {summary['competition_data_size']}")
        print(f"- Total unique occupations: {summary['total_unique_occupations']}")
        print(f"- Company unique occupations: {summary['company_unique_occupations']}")
        print(f"- Competition unique occupations: {summary['competition_unique_occupations']}")
        print(f"- Common occupations: {summary['common_occupations']}")
        
        # Display similarity metrics
        JobsGapVisualizer.display_similarity_metrics(summary['similarity_metrics'])
        
        # Create visualizations
        print("\nGenerating visualizations...")
        
        # 1. Basic histogram comparison
        print("1. Creating histogram comparison...")
        JobsGapVisualizer.plot_occupation_histogram(
            analyzer.my_company_df, 
            analyzer.competition_by_sector_df, 
            sector_name
        )
        
        # 2. Radar plot
        print("2. Creating radar plot...")
        radar_data = analyzer.create_radar_data()
        JobsGapVisualizer.create_radar_plot(radar_data)
        
        # 3. Bubble chart
        print("3. Creating bubble chart...")
        bubble_data = analyzer.create_bubble_data(n_occupations)
        JobsGapVisualizer.create_bubble_chart(bubble_data)
        
        # 4. Treemap
        print("4. Creating treemap...")
        treemap_data = analyzer.create_treemap_data(n_occupations)
        JobsGapVisualizer.create_treemap(treemap_data)
        
        # 5. Combined histogram
        print("5. Creating combined histogram...")
        combined_data = analyzer.create_combined_data()
        JobsGapVisualizer.plot_combined_histogram(combined_data)
        
        print(f"\n{'='*80}")
        print("DASHBOARD COMPLETE")
        print(f"{'='*80}")

    @staticmethod
    def plot_common_occupation_density_difference(my_company_df: pd.DataFrame,
                                                 competition_df: pd.DataFrame,
                                                 sector_name: str,
                                                 figsize: tuple = (12, 8),
                                                 max_occupations: int = 15) -> None:
        """
        Plot the difference in density (company - competition) for common occupations only,
        with scatter plots for company and competition densities.
        """
        # Get value counts (densities)
        company_counts = my_company_df['occupations'].value_counts(normalize=True)
        competition_counts = competition_df['occupations'].value_counts(normalize=True)
        
        # Find common occupations
        common_occupations = list(set(company_counts.index) & set(competition_counts.index))
        if len(common_occupations) > max_occupations:
            # Optionally, select the most frequent in company data
            common_occupations = company_counts.loc[common_occupations].sort_values(ascending=False).head(max_occupations).index.tolist()
        
        # Prepare data for plotting
        company_density = company_counts[common_occupations]
        competition_density = competition_counts[common_occupations]
        density_diff = company_density - competition_density
        
        x = np.arange(len(common_occupations))
        
        plt.figure(figsize=figsize)
        # Bar plot for density difference
        plt.bar(x, density_diff, color='gray', alpha=0.5, label='Company - Competition Density')
        # Scatter for company
        plt.scatter(x, company_density, color='blue', label='Company Density', zorder=5)
        # Scatter for competition
        plt.scatter(x, competition_density, color='red', label='Competition Density', zorder=5)
        
        plt.xticks(x, common_occupations, rotation=90)
        plt.xlabel('Occupation')
        plt.ylabel('Density Difference')
        plt.title(f'{sector_name} - Density Difference (Company - Competition) for Common Occupations')
        plt.legend()
        plt.tight_layout()
        # Don't show the plot, let the calling function save it

    @staticmethod
    def plot_density_difference_all(my_company_df: pd.DataFrame,
                                    competition_df: pd.DataFrame,
                                    sector_name: str,
                                    figsize: tuple = (12, 8),
                                    max_occupations: int = 15,
                                    selection_method: str = 'both') -> None:
        """
        Plot the density difference (company - competition) for all occupations shown in the histogram plot.
        For missing entries in either company or competition, use a value of 0.
        Also overlay scatter plots for the company and competition densities.
        """
        # Determine top occupations based on selection_method
        if selection_method == 'both':
            occupation_counts_company = my_company_df['occupations'].value_counts()
            occupation_counts_competition = competition_df['occupations'].value_counts()
            n_occupations_to_show_company = min(len(occupation_counts_company), max_occupations)
            n_occupations_to_show_competition = min(len(occupation_counts_competition), max_occupations)
            top_occupations_company = occupation_counts_company.head(n_occupations_to_show_company).index.tolist()
            top_occupations_competition = occupation_counts_competition.head(n_occupations_to_show_competition).index.tolist()
            top_occupations = list(set(top_occupations_company).union(top_occupations_competition))
        else:
            if selection_method == 'company':
                occupation_counts = my_company_df['occupations'].value_counts()
            elif selection_method == 'competition':
                occupation_counts = competition_df['occupations'].value_counts()
            else:  # 'combined'
                occupation_counts = pd.concat([
                    my_company_df['occupations'], 
                    competition_df['occupations']
                ]).value_counts()
            n_occupations_to_show = min(len(occupation_counts), max_occupations)
            top_occupations = occupation_counts.head(n_occupations_to_show).index.tolist()

        # Get densities, fill missing with 0
        company_density = my_company_df['occupations'].value_counts(normalize=True).reindex(top_occupations, fill_value=0)
        competition_density = competition_df['occupations'].value_counts(normalize=True).reindex(top_occupations, fill_value=0)
        density_diff = company_density - competition_density
        x = np.arange(len(top_occupations))

        plt.figure(figsize=figsize)
        plt.bar(x, density_diff, color='gray', alpha=0.7, label='Company - Competition Density')
        # Scatter for company
        plt.scatter(x, company_density, color='blue', label='Company Density', zorder=5)
        # Scatter for competition
        plt.scatter(x, competition_density, color='red', label='Competition Density', zorder=5)
        plt.xticks(x, top_occupations, rotation=90)
        plt.xlabel('Occupation')
        plt.ylabel('Density / Density Difference')
        plt.title(f'{sector_name} - Density Difference (Company - Competition) for Top Occupations')
        plt.legend()
        plt.tight_layout()
        # Don't show the plot, let the calling function save it

    @staticmethod
    def plot_density_difference_ratio_company(my_company_df: pd.DataFrame,
                                             competition_df: pd.DataFrame,
                                             sector_name: str,
                                             figsize: tuple = (12, 8),
                                             max_occupations: int = 15,
                                             selection_method: str = 'both') -> None:
        """
        Plot the ratio (company_density - competition_density) / company_density for all top occupations.
        For company_density == 0, set the ratio to np.nan.
        Overlay a scatter plot of the company_density values.
        Show both positive and negative ratios clearly, with a horizontal line at y=0.
        """
        import matplotlib.pyplot as plt
        import numpy as np
        import pandas as pd

        # Determine top occupations based on selection_method
        if selection_method == 'both':
            occupation_counts_company = my_company_df['occupations'].value_counts()
            occupation_counts_competition = competition_df['occupations'].value_counts()
            n_occupations_to_show_company = min(len(occupation_counts_company), max_occupations)
            n_occupations_to_show_competition = min(len(occupation_counts_competition), max_occupations)
            top_occupations_company = occupation_counts_company.head(n_occupations_to_show_company).index.tolist()
            top_occupations_competition = occupation_counts_competition.head(n_occupations_to_show_competition).index.tolist()
            top_occupations = list(set(top_occupations_company).union(top_occupations_competition))
        else:
            if selection_method == 'company':
                occupation_counts = my_company_df['occupations'].value_counts()
            elif selection_method == 'competition':
                occupation_counts = competition_df['occupations'].value_counts()
            else:  # 'combined'
                occupation_counts = pd.concat([
                    my_company_df['occupations'], 
                    competition_df['occupations']
                ]).value_counts()
            n_occupations_to_show = min(len(occupation_counts), max_occupations)
            top_occupations = occupation_counts.head(n_occupations_to_show).index.tolist()

        # Get densities, fill missing with 0
        company_density = my_company_df['occupations'].value_counts(normalize=True).reindex(top_occupations, fill_value=0)
        competition_density = competition_df['occupations'].value_counts(normalize=True).reindex(top_occupations, fill_value=0)
        # Compute ratio, avoid division by zero
        with np.errstate(divide='ignore', invalid='ignore'):
            ratio = (company_density - competition_density) / company_density
            # When company_density == 0, set ratio to -1 for plotting
            ratio[company_density == 0] = -1
        x = np.arange(len(top_occupations))

        # Choose colors: green for positive, orange for negative
        bar_colors = ['#4CAF50' if val >= 0 else '#FF9800' for val in ratio]

        plt.figure(figsize=figsize)
        plt.bar(x, ratio, color='purple', alpha=0.7, label='(Company - Competition) / Company')
        plt.scatter(x, company_density, color='blue', label='Company Density', zorder=5)
        plt.axhline(0, color='black', linewidth=1, linestyle='--')
        plt.xticks(x, top_occupations, rotation=90)
        plt.xlabel('Occupation')
        plt.ylabel('Relative Density Difference (Ratio, w.r.t. Competition)')
        plt.title(f'{sector_name} - Relative Density Difference (w.r.t. Competition) for Top Occupations')
        plt.legend()
        plt.tight_layout()
        # Don't show the plot, let the calling function save it


class SkillsGapVisualizer:
    """
    A class for creating skills gap analysis visualizations.
    """
    
    @staticmethod
    def plot_skills_histogram(sorted_my_ad_df: pd.DataFrame,
                             renamed_sorted_normalized_df: pd.DataFrame,
                             n_skills: int = 10,
                             figsize: tuple = (12, 8)) -> None:
        """
        Plot histogram comparison of skills distributions.
        
        Args:
            sorted_my_ad_df (pd.DataFrame): Job ad skills data
            renamed_sorted_normalized_df (pd.DataFrame): Sector average skills data
            n_skills (int): Number of top skills to display
            figsize (tuple): Figure size for the plot
        """
        plt.figure(figsize=figsize)
        
        # Plot first distribution
        sns.histplot(
            x=sorted_my_ad_df.columns[0:n_skills],
            weights=sorted_my_ad_df.iloc[0,0:n_skills],
            color='blue',
            alpha=0.5,
            label='My Job Ad',
            stat='probability'
        )
        
        # Plot second distribution
        sns.histplot(
            x=renamed_sorted_normalized_df.columns[0:n_skills],
            weights=renamed_sorted_normalized_df.iloc[0,0:n_skills],
            color='red',
            alpha=0.5,
            label='Sector Average',
            stat='probability'
        )
        
        # Customize the plot
        plt.xticks(rotation=90)
        plt.legend()
        plt.title('Top Skills Distribution: My Job Ad vs Sector Average')
        plt.xlabel('Skills')
        plt.ylabel('Probability')
        plt.tight_layout()
        # Don't show the plot, let the calling function save it
    
    @staticmethod
    def create_skills_radar_plot(sorted_my_ad_df: pd.DataFrame,
                                renamed_sorted_normalized_df: pd.DataFrame,
                                n_skills: int = 7) -> None:
        """
        Create radar plot for skills comparison.
        
        Args:
            sorted_my_ad_df (pd.DataFrame): Job ad skills data
            renamed_sorted_normalized_df (pd.DataFrame): Sector average skills data
            n_skills (int): Number of top skills to display
        """
        sector_skills = renamed_sorted_normalized_df.columns[:n_skills]
        my_ad_skills = sorted_my_ad_df.columns[:n_skills]
        
        # Ensure both have the same skills for comparison
        skills = list(set(sector_skills).union(my_ad_skills))
        
        # Get values for the common skills
        sector_values = renamed_sorted_normalized_df[skills].iloc[0].values
        my_ad_values = sorted_my_ad_df[skills].iloc[0].values
        
        # Normalize the values to sum to 1
        sector_values = sector_values / np.sum(sector_values)
        my_ad_values = my_ad_values / np.sum(my_ad_values)
        
        # Create the radar plot
        fig = go.Figure()
        
        # Add sector average trace
        fig.add_trace(go.Scatterpolar(
            r=sector_values,
            theta=skills,
            fill='toself',
            name='Sector Average',
            line_color='red',
            opacity=0.5
        ))
        
        # Add my job ad trace
        fig.add_trace(go.Scatterpolar(
            r=my_ad_values,
            theta=skills,
            fill='toself',
            name='My Job Ad',
            line_color='blue',
            opacity=0.5
        ))
        
        # Update layout
        fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, max(np.max(sector_values), np.max(my_ad_values))]
                )),
            showlegend=True,
            title='Skills Comparison: My Job Ad vs Sector Average'
        )
        
        # Return the figure (don't show it)
        return fig
    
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
        # Get the first n_skills from both distributions
        sector_skills = renamed_sorted_normalized_df.columns[:n_skills]
        my_ad_skills = sorted_my_ad_df.columns[:n_skills]
        
        # Create a union of the skills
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
        
        # Create a DataFrame for the treemap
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
        
        # Check if the DataFrame is empty after filtering
        if df_melted.empty:
            print("No skills with positive values to display in the treemap.")
            return None
        
        # Create the treemap
        fig = px.treemap(df_melted, path=['Type', 'Skill'], values='Value',
                        title='Normalized Skills Comparison: My Job Ad vs Sector Average',
                        color='Value', color_continuous_scale='RdBu')
        
        # Return the figure (don't show it)
        return fig 