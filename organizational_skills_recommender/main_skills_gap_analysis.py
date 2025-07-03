#!/usr/bin/env python3
"""
Main Skills Gap Analysis Script

This script performs a comprehensive skills gap analysis between job advertisements 
and sector averages. It includes data loading, preprocessing, and multiple 
visualization techniques to understand skills gaps.

All visualizations are automatically saved to a 'visualizations' folder.
"""

import os
import sys
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')  # Set non-interactive backend to prevent hanging
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.graph_objects as go
import plotly.express as px
import warnings
from datetime import datetime
warnings.filterwarnings('ignore')

# Import custom modules
from skills_gap_analysis import SkillsGapAnalyzer, DEFAULT_SKILLS, create_sample_skills_data
from skills_gap_visualizations import SkillsGapVisualizer, prepare_skills_data_for_visualization, print_skills_summary

class MainSkillsGapAnalysis:
    """
    Main class for running the complete skills gap analysis pipeline.
    """
    
    def __init__(self, output_dir="visualizations", visualizations_to_create=None):
        """
        Initialize the analysis.
        
        Args:
            output_dir (str): Directory to save visualizations
            visualizations_to_create (list): List of visualizations to create. 
                                            Options: ['histogram', 'radar', 'bubble', 'treemap', 'differences', 'unique']
                                            If None, all visualizations will be created.
        """
        self.analyzer = SkillsGapAnalyzer()
        self.visualizer = SkillsGapVisualizer()
        self.output_dir = output_dir
        self.loaded_files = None
        self.merged_df = None
        self.company_processed_df = None
        self.competition_processed_df = None
        self.comparison_data = None
        
        # Available visualizations
        self.available_visualizations = {
            'histogram': 'Skills Distribution Histogram',
            'radar': 'Skills Radar Plot', 
            'bubble': 'Skills Bubble Chart',
            'treemap': 'Skills Treemap',
            'differences': 'Skills Weight Differences',
            'unique': 'Unique Skills Analysis'
        }
        
        # Set which visualizations to create
        if visualizations_to_create is None:
            self.visualizations_to_create = list(self.available_visualizations.keys())
        else:
            # Validate provided visualizations
            invalid_viz = [v for v in visualizations_to_create if v not in self.available_visualizations]
            if invalid_viz:
                raise ValueError(f"Invalid visualizations: {invalid_viz}. Available options: {list(self.available_visualizations.keys())}")
            self.visualizations_to_create = visualizations_to_create
        
        # Create output directory
        self._create_output_directory()
        
        # Set up matplotlib for saving plots
        plt.ioff()  # Turn off interactive mode
        
    def _create_output_directory(self):
        """Create the output directory for visualizations."""
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)
            print(f"✅ Created visualizations directory: {self.output_dir}")
        else:
            print(f"📁 Using existing visualizations directory: {self.output_dir}")
    
    def _save_plotly_figure(self, fig, filename):
        """Save a Plotly figure as HTML and PNG."""
        html_path = os.path.join(self.output_dir, f"{filename}.html")
        png_path = os.path.join(self.output_dir, f"{filename}.png")
        
        # Save as HTML
        fig.write_html(html_path)
        
        # Save as PNG (requires kaleido package)
        try:
            fig.write_image(png_path, width=800, height=600)
            print(f"   ✅ Saved: {filename}.html and {filename}.png")
        except Exception as e:
            print(f"   ✅ Saved: {filename}.html (PNG save failed: {e})")
    
    def _save_matplotlib_figure(self, filename):
        """Save a matplotlib figure."""
        png_path = os.path.join(self.output_dir, f"{filename}.png")
        plt.savefig(png_path, dpi=300, bbox_inches='tight')
        plt.close()  # Close the figure to free memory
        print(f"   ✅ Saved: {filename}.png")

    def load_data(self):
        """
        Section 1: Load and merge data files.
        """
        print("="*70)
        print("📊 SECTION 1: LOADING DATA")
        print("="*70)
        
        # Load filtered jobs files
        try:
            self.loaded_files = self.analyzer.load_filtered_jobs_files(
                file_types={"K": 2, "S": [2, 3], "T": 2},
                file_category="level",
                data_dir="../Data/filtered_jobs"
            )
        except Exception as e:
            print(f"⚠️ Could not load from Data/filtered_jobs: {e}")
            print("Creating sample data for demonstration...")
            # Create sample data for demonstration
            sample_data = create_sample_skills_data(DEFAULT_SKILLS, 'sample_skills_data.csv')
            sample_expanded = pd.concat([sample_data] * 10, ignore_index=True)
            sample_expanded.insert(0, 'job_id', range(len(sample_expanded)))
            sample_expanded.to_csv('sample_merged_skills.csv', index=False)
            self.analyzer.merged_df = self.analyzer.load_merged_data('sample_merged_skills.csv')
            self.loaded_files = {"sample": sample_expanded}
            self.analyzer.loaded_files = self.loaded_files

        # Display information about loaded files
        if self.loaded_files:
            print(f"\n📂 Loaded Files Summary:")
            for key, df in self.loaded_files.items():
                print(f"   {key}: {df.shape[0]} rows, {df.shape[1]} columns")
        else:
            print("⚠️ No files were loaded. Check your data directory and file specifications.")
            return False
            
        # Merge loaded files
        if self.loaded_files and len(self.loaded_files) > 1:
            self.merged_df = self.analyzer.merge_loaded_files(merge_method="advanced_concat")
        elif self.loaded_files and len(self.loaded_files) == 1:
            first_key = list(self.loaded_files.keys())[0]
            self.merged_df = self.loaded_files[first_key].copy()
            self.analyzer.merged_df = self.merged_df
            print(f"✅ Using single loaded file: {first_key}")
        else:
            print("⚠️ No files available for merging")
            return False

        if self.merged_df is not None:
            print(f"\n📊 Final Merged Data Overview:")
            print(f"   Shape: {self.merged_df.shape}")
            print(f"   Number of job postings: {len(self.merged_df)}")
            print(f"   Number of skills columns: {len(self.merged_df.columns) - 1}")
        
        return True

    def preprocess_data(self):
        """
        Section 2: Preprocess data including aggregation and normalization.
        """
        print("\n" + "="*70)
        print("🔄 SECTION 2: PREPROCESSING DATA")
        print("="*70)
        
        # Step 1: Aggregate skills data
        print("🔄 Aggregating skills data...")
        aggregated_df = self.analyzer.aggregate_skills_data()
        
        if aggregated_df is not None:
            print(f"📈 Aggregated data shape: {aggregated_df.shape}")

        # Step 2: Process Competition data (sector average)
        print("\n" + "="*60)
        print("🔍 PROCESSING COMPETITION DATA")
        print("="*60)
        
        self.competition_processed_df = self.analyzer.process_skills_data(
            self.analyzer.merged_df,
            name="Competition",
            use_esco_mapping=True,
            geo_file_path="../Data/geo.xlsx"
        )
        
        if self.competition_processed_df is None:
            print("❌ Competition data processing failed.")
            return False
            
        # Store in analyzer instance variables for compare_skills method
        self.analyzer.renamed_sorted_normalized_df = self.competition_processed_df

        # Step 3: Process Company data (sample job ad)
        print("\n" + "="*60)
        print("📊 PROCESSING COMPANY DATA")
        print("="*60)
        
        # Choose 1st row of merged_df as sample job ad
        my_ad_df = pd.DataFrame([self.analyzer.merged_df.iloc[0,1:]], 
                               columns=self.analyzer.merged_df.columns[1:])
        
        self.company_processed_df = self.analyzer.process_skills_data(
            my_ad_df,
            name="Company",
            use_esco_mapping=True,
            geo_file_path="../Data/geo.xlsx"
        )
        
        if self.company_processed_df is None:
            print("❌ Company data processing failed.")
            return False
            
        # Store in analyzer instance variables for compare_skills method
        self.analyzer.sorted_my_ad_df = self.company_processed_df

        # Step 4: Set number of skills for comparison
        self.visualizer.number_of_skills(self.competition_processed_df, per_skills=0.1)
        
        # Step 5: Compare skills
        print("\n🔄 Comparing skills between job ad and sector...")
        self.comparison_data = self.analyzer.compare_skills(
            sorted_my_ad_df=self.company_processed_df,
            renamed_sorted_normalized_df=self.competition_processed_df,
            n_skills=self.visualizer.n_skills
        )
        
        # Check if comparison was successful
        if self.comparison_data is None:
            print("❌ Skills comparison failed. Check that both company and competition data were processed successfully.")
            return False
        
        # Print detailed summary
        print_skills_summary(self.comparison_data, n_top=5)
        
        return True

    def create_individual_visualizations(self):
        """
        Section 3: Create individual visualizations and save them.
        """
        print("\n" + "="*70)
        print("🎨 SECTION 3: CREATING INDIVIDUAL VISUALIZATIONS")
        print("="*70)
        
        print(f"📋 Selected visualizations: {', '.join([self.available_visualizations[v] for v in self.visualizations_to_create])}")
        print(f"📁 Saving to: {self.output_dir}")
        
        # 3.1 Skills Distribution Histogram
        if 'histogram' in self.visualizations_to_create:
            print("\n📊 Creating Skills Distribution Histogram...")
            plt.figure(figsize=(14, 8))
            
            # Create histogram directly without calling the method that shows the plot
            n_skills = self.visualizer.n_skills
            
            # Plot job ad distribution
            sns.histplot(
                x=self.company_processed_df.columns[:n_skills],
                weights=self.company_processed_df.iloc[0, :n_skills],
                color='blue',
                alpha=0.6,
                label='My Job Ad',
                stat='density'
            )
            
            # Plot sector average distribution
            sns.histplot(
                x=self.competition_processed_df.columns[:n_skills],
                weights=self.competition_processed_df.iloc[0, :n_skills],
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
            
            self._save_matplotlib_figure("01_skills_histogram")
        
        # 3.2 Skills Radar Plot
        if 'radar' in self.visualizations_to_create:
            print("\n🕸️ Creating Skills Radar Plot...")
            
            # Get top skills from both datasets
            sector_skills = self.competition_processed_df.columns[:self.visualizer.n_skills]
            my_ad_skills = self.company_processed_df.columns[:self.visualizer.n_skills]
            
            # Create union of skills for comparison
            skills = list(set(sector_skills).union(my_ad_skills))
            
            # Get values for common skills, fill missing with 0
            sector_values = []
            my_ad_values = []
            
            for skill in skills:
                sector_val = self.competition_processed_df[skill].iloc[0] if skill in self.competition_processed_df.columns else 0
                ad_val = self.company_processed_df[skill].iloc[0] if skill in self.company_processed_df.columns else 0
                sector_values.append(sector_val)
                my_ad_values.append(ad_val)
            
            # Normalize values
            sector_values = np.array(sector_values)
            my_ad_values = np.array(my_ad_values)
            
            if sector_values.sum() > 0:
                sector_values = sector_values / sector_values.sum()
            if my_ad_values.sum() > 0:
                my_ad_values = my_ad_values / my_ad_values.sum()
            
            # Create radar chart
            fig_radar = go.Figure()
            
            # Add traces
            fig_radar.add_trace(go.Scatterpolar(
                r=sector_values,
                theta=skills,
                fill='toself',
                name='Sector Average',
                line_color='red',
                opacity=0.6
            ))
            
            fig_radar.add_trace(go.Scatterpolar(
                r=my_ad_values,
                theta=skills,
                fill='toself',
                name='My Job Ad',
                line_color='blue',
                opacity=0.6
            ))
            
            fig_radar.update_layout(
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
            
            self._save_plotly_figure(fig_radar, "02_skills_radar_plot")
        
        # 3.3 Skills Bubble Chart
        if 'bubble' in self.visualizations_to_create:
            print("\n🫧 Creating Skills Bubble Chart...")
            # Get top skills from both datasets
            sector_skills = self.competition_processed_df.columns[:self.visualizer.n_skills]
            my_ad_skills = self.company_processed_df.columns[:self.visualizer.n_skills]
            
            # Prepare data for bubble chart
            all_skills = list(set(sector_skills).union(my_ad_skills))
            
            sector_values = []
            my_ad_values = []
            
            for skill in all_skills:
                sector_val = self.competition_processed_df[skill].iloc[0] if skill in self.competition_processed_df.columns else 0
                ad_val = self.company_processed_df[skill].iloc[0] if skill in self.company_processed_df.columns else 0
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
            fig_bubble = px.scatter(df_melted, x='Skill', y='Value', color='Type', size='Value',
                                   title='Skills Comparison: My Job Ad vs Sector Average (Bubble Chart)',
                                   hover_name='Skill', size_max=60)
            
            fig_bubble.update_layout(xaxis_tickangle=-45, width=1000, height=600)
            self._save_plotly_figure(fig_bubble, "03_skills_bubble_chart")
        
        # 3.4 Skills Treemap
        if 'treemap' in self.visualizations_to_create:
            print("\n🗺️ Creating Skills Treemap...")
            # Create treemap for sector data
            sector_top_skills = self.competition_processed_df.columns[:self.visualizer.n_skills]
            sector_top_values = self.competition_processed_df.iloc[0, :self.visualizer.n_skills]
            
            fig_treemap = go.Figure(go.Treemap(
                labels=sector_top_skills,
                values=sector_top_values,
                parents=[""] * len(sector_top_skills),
                textinfo="label+value+percent entry"
            ))
            
            fig_treemap.update_layout(
                title=f"Top {self.visualizer.n_skills} Skills - Sector Average (Treemap)",
                width=800,
                height=600
            )
            
            self._save_plotly_figure(fig_treemap, "04_skills_treemap")
        
        # 3.5 Skills Weight Differences
        if 'differences' in self.visualizations_to_create:
            print("\n📈 Creating Skills Weight Differences Plot...")
            common_skills_df = self.comparison_data['common']
            
            if not common_skills_df.empty:
                plt.figure(figsize=(12, 8))
                
                # Create the difference plot
                differences = common_skills_df['difference']
                skills = common_skills_df['skill']
                
                # Create bar plot
                bars = plt.bar(range(len(skills)), differences, 
                              color=['red' if x < 0 else 'blue' for x in differences],
                              alpha=0.7)
                
                # Add scatter overlay for actual probabilities
                y_job_ad = common_skills_df['my_ad_prob']
                y_sector = common_skills_df['sector_prob']
                
                plt.scatter(range(len(skills)), y_job_ad, color='blue', s=100, 
                           alpha=0.8, label='Job Ad Probability', zorder=5)
                plt.scatter(range(len(skills)), y_sector, color='red', s=100, 
                           alpha=0.8, label='Sector Probability', zorder=5)
                
                plt.axhline(y=0, color='black', linestyle='-', alpha=0.3)
                plt.xticks(range(len(skills)), skills, rotation=45, ha='right')
                plt.xlabel('Skills')
                plt.ylabel('Probability / Difference')
                plt.title('Skills Weight Differences (Job Ad vs Sector)')
                plt.legend()
                plt.grid(True, alpha=0.3)
                plt.tight_layout()
                
                self._save_matplotlib_figure("05_skills_weight_differences")
        
        # 3.6 Unique Skills Analysis
        if 'unique' in self.visualizations_to_create:
            print("\n🔍 Creating Unique Skills Analysis...")
            only_ad_df = self.comparison_data['only_in_ad']
            only_sector_df = self.comparison_data['only_in_sector']
            
            if not only_ad_df.empty or not only_sector_df.empty:
                fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 8))
                
                # Plot unique job ad skills
                if not only_ad_df.empty:
                    only_ad_top = only_ad_df.head(10)
                    ax1.barh(range(len(only_ad_top)), only_ad_top['my_ad_prob'], color='blue', alpha=0.7)
                    ax1.set_yticks(range(len(only_ad_top)))
                    ax1.set_yticklabels(only_ad_top['skill'], fontsize=8)
                    ax1.set_xlabel('Probability')
                    ax1.set_title('Skills Unique to Job Ad')
                    ax1.invert_yaxis()
                
                # Plot unique sector skills
                if not only_sector_df.empty:
                    only_sector_top = only_sector_df.head(10)
                    ax2.barh(range(len(only_sector_top)), only_sector_top['sector_prob'], color='red', alpha=0.7)
                    ax2.set_yticks(range(len(only_sector_top)))
                    ax2.set_yticklabels(only_sector_top['skill'], fontsize=8)
                    ax2.set_xlabel('Probability')
                    ax2.set_title('Skills Unique to Sector')
                    ax2.invert_yaxis()
                
                plt.tight_layout()
                self._save_matplotlib_figure("06_unique_skills_analysis")

    def create_comprehensive_analysis(self):
        """
        Section 4: Create comprehensive analysis combining all visualizations.
        """
        print("\n" + "="*70)
        print("📊 SECTION 4: COMPREHENSIVE ANALYSIS")
        print("="*70)
        
        print("🔍 Creating comprehensive analysis...")
        
        # Analysis summary metrics
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(16, 12))
        
        # Top skills comparison
        company_top = self.company_processed_df.iloc[0, :5]
        competition_top = self.competition_processed_df.iloc[0, :5]
        
        x = np.arange(len(company_top))
        width = 0.35
        
        ax1.bar(x - width/2, company_top.values, width, label='Company', alpha=0.7)
        ax1.bar(x + width/2, competition_top.values, width, label='Competition', alpha=0.7)
        ax1.set_xlabel('Skills')
        ax1.set_ylabel('Probability')
        ax1.set_title('Top 5 Skills Comparison')
        ax1.set_xticks(x)
        ax1.set_xticklabels(company_top.index, rotation=45, ha='right')
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        
        # Skills overlap pie chart
        common_count = len(self.comparison_data['common'])
        unique_ad_count = len(self.comparison_data['only_in_ad'])
        unique_sector_count = len(self.comparison_data['only_in_sector'])
        
        labels = ['Common Skills', 'Unique to Job Ad', 'Unique to Sector']
        sizes = [common_count, unique_ad_count, unique_sector_count]
        colors = ['green', 'blue', 'red']
        
        ax2.pie(sizes, labels=labels, colors=colors, autopct='%1.1f%%', startangle=90)
        ax2.set_title('Skills Distribution Overview')
        
        # Common skills differences (if any)
        if not self.comparison_data['common'].empty:
            common_skills = self.comparison_data['common'].head(5)
            ax3.bar(range(len(common_skills)), common_skills['difference'], 
                   color=['red' if x < 0 else 'blue' for x in common_skills['difference']])
            ax3.set_xlabel('Common Skills')
            ax3.set_ylabel('Difference')
            ax3.set_title('Top 5 Common Skills Differences')
            ax3.set_xticks(range(len(common_skills)))
            ax3.set_xticklabels(common_skills.index, rotation=45, ha='right')
            ax3.axhline(y=0, color='black', linestyle='-', alpha=0.3)
            ax3.grid(True, alpha=0.3)
        
        # Skills distribution comparison
        ax4.hist([self.company_processed_df.iloc[0, :20].values, 
                 self.competition_processed_df.iloc[0, :20].values], 
                bins=10, alpha=0.7, label=['Company', 'Competition'])
        ax4.set_xlabel('Skill Probability')
        ax4.set_ylabel('Frequency')
        ax4.set_title('Skills Probability Distribution (Top 20)')
        ax4.legend()
        ax4.grid(True, alpha=0.3)
        
        # Analysis summary metrics
        ax4.text(0.1, 0.8, f"📊 Analysis Summary", fontsize=16, weight='bold', transform=ax4.transAxes)
        summary_text = f"""
Skills analyzed: {len(self.competition_processed_df.columns)}
Common skills: {len(self.comparison_data['common'])}
Job ad unique: {len(self.comparison_data['only_in_ad'])}
Sector unique: {len(self.comparison_data['only_in_sector'])}

Top differences:"""
        
        # Add top differences
        if not self.comparison_data['common'].empty:
            top_diff = self.comparison_data['common'].head(3)
            for i, (_, row) in enumerate(top_diff.iterrows()):
                summary_text += f"\n{i+1}. {row['skill']}: {row['difference']:+.3f}"
        
        ax4.text(0.1, 0.6, summary_text, fontsize=10, transform=ax4.transAxes, 
                verticalalignment='top', family='monospace')
        ax4.axis('off')
        
        plt.tight_layout()
        self._save_matplotlib_figure("comprehensive_analysis")
        
        print("✅ Comprehensive analysis saved!")

    def generate_summary_report(self):
        """
        Section 5: Generate a text summary report.
        """
        print("\n" + "="*70)
        print("📝 SECTION 5: GENERATING SUMMARY REPORT")
        print("="*70)
        
        summary = self.analyzer.get_analysis_summary()
        
        report = f"""
SKILLS GAP ANALYSIS REPORT
==========================
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

EXECUTIVE SUMMARY
-----------------
Total skills analyzed: {summary.get('total_skills_analyzed', 'N/A')}
Common skills count: {summary.get('common_skills_count', 'N/A')}
Job ad unique skills: {summary.get('unique_ad_skills_count', 'N/A')}
Sector unique skills: {summary.get('unique_sector_skills_count', 'N/A')}

TOP JOB AD SKILLS
-----------------
{chr(10).join([f"{i+1}. {skill}" for i, skill in enumerate(summary.get('job_ad_top_skills', []))])}

TOP SECTOR SKILLS
-----------------
{chr(10).join([f"{i+1}. {skill}" for i, skill in enumerate(summary.get('sector_top_skills', []))])}

SKILLS GAP ANALYSIS
-------------------
"""
        
        comparison_data = summary.get('comparison_data', {})
        if comparison_data:
            if not comparison_data['common'].empty:
                report += "\nCommon Skills (sorted by difference):\n"
                for i, (_, row) in enumerate(comparison_data['common'].head(10).iterrows(), 1):
                    report += f"{i}. {row['skill']}: {row['difference']:+.4f}\n"
            
            if not comparison_data['only_in_ad'].empty:
                report += "\nSkills Unique to Job Ad:\n"
                for i, (_, row) in enumerate(comparison_data['only_in_ad'].head(10).iterrows(), 1):
                    report += f"{i}. {row['skill']}: {row['my_ad_prob']:.4f}\n"
            
            if not comparison_data['only_in_sector'].empty:
                report += "\nSkills Unique to Sector (Gaps):\n"
                for i, (_, row) in enumerate(comparison_data['only_in_sector'].head(10).iterrows(), 1):
                    report += f"{i}. {row['skill']}: {row['sector_prob']:.4f}\n"
        
        # Save report to file
        report_path = os.path.join(self.output_dir, "skills_gap_analysis_report.txt")
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report)
        
        print(f"📄 Report saved to: {report_path}")
        print("\n" + "="*50)
        print("📊 SUMMARY STATISTICS")
        print("="*50)
        print(f"✅ Visualizations created: {len(self.visualizations_to_create)}")
        print(f"✅ Files saved to: {self.output_dir}")
        print(f"✅ Analysis completed successfully!")

    def run_complete_analysis(self):
        """
        Run the complete skills gap analysis pipeline.
        """
        try:
            print("🚀 STARTING COMPREHENSIVE SKILLS GAP ANALYSIS")
            print("="*70)
            
            # Step 1: Load data
            if not self.load_data():
                print("❌ Data loading failed.")
                return False
            
            # Step 2: Preprocess data
            if not self.preprocess_data():
                print("❌ Data preprocessing failed.")
                return False
            
            # Step 3: Create visualizations
            if self.visualizations_to_create:
                self.create_individual_visualizations()
            
            # Step 4: Create comprehensive analysis (only if multiple visualizations or specifically requested)
            # Only create comprehensive analysis if:
            # - More than one visualization is requested, OR
            # - All visualizations are being created
            should_create_comprehensive = (
                len(self.visualizations_to_create) > 1 or 
                len(self.visualizations_to_create) == len(self.available_visualizations)
            )
            
            if should_create_comprehensive:
                self.create_comprehensive_analysis()
            else:
                print(f"\n📊 Skipping comprehensive analysis (single visualization mode: {self.visualizations_to_create})")
            
            # Step 5: Generate summary report
            self.generate_summary_report()
            
            print("\n🎉 ANALYSIS COMPLETED SUCCESSFULLY!")
            print("="*70)
            return True
            
        except Exception as e:
            print(f"❌ Error during analysis: {e}")
            import traceback
            traceback.print_exc()
            print("❌ Analysis failed.")
            return False

    def print_available_visualizations(self):
        """Print available visualization options."""
        print("\n📊 Available Visualizations:")
        print("=" * 40)
        for key, description in self.available_visualizations.items():
            status = "✅" if key in self.visualizations_to_create else "❌"
            print(f"  {status} {key}: {description}")
        print("=" * 40)


def main():
    """
    Main function to run the skills gap analysis.
    """
    # Check if running from correct directory
    if not os.path.exists("skills_gap_analysis.py"):
        print("⚠️ Please run this script from the organizational_skills_recommender/ directory")
        print("   Example: cd organizational_skills_recommender && python main_skills_gap_analysis.py")
        return
    
    print("🚀 SKILLS GAP ANALYSIS SCRIPT")
    print("=" * 50)
    print("\n💡 Usage Examples:")
    print("1. Generate all visualizations:")
    print("   analysis = MainSkillsGapAnalysis()")
    print("   analysis.run_complete_analysis()")
    print("\n2. Generate only specific visualizations:")
    print("   analysis = MainSkillsGapAnalysis(visualizations_to_create=['histogram', 'radar'])")
    print("   analysis.run_complete_analysis()")
    print("\n3. Available visualization options:")
    print("   ['histogram', 'radar', 'bubble', 'treemap', 'differences', 'unique']")
    print("\n" + "=" * 50)
    
    # Create and run analysis with all visualizations by default
    analysis = MainSkillsGapAnalysis(output_dir="visualizations")
    
    # Show which visualizations will be created
    analysis.print_available_visualizations()
    
    # Ask user if they want to proceed
    response = input("\n🤔 Do you want to proceed with all visualizations? (y/n): ").lower().strip()
    
    if response in ['y', 'yes']:
        success = analysis.run_complete_analysis()
        
        if success:
            print("\n✅ Skills gap analysis completed successfully!")
        else:
            print("\n❌ Skills gap analysis failed. Check error messages above.")
    else:
        print("\n📝 To run with specific visualizations, modify the script or use:")
        print("   analysis = MainSkillsGapAnalysis(visualizations_to_create=['histogram', 'radar'])")
        print("   analysis.run_complete_analysis()")


if __name__ == "__main__":
    main() 