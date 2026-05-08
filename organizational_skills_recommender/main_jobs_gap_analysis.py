#!/usr/bin/env python3
"""
Main Jobs Gap Analysis Script

This script performs a comprehensive jobs gap analysis between company occupation 
distributions and sector competition data. It includes data loading, preprocessing, 
and multiple visualization techniques to understand occupation gaps.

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
from jobs_gap_analysis import JobsGapAnalyzer, create_default_occupation_labels

# Try to import visualization module
try:
    from jobs_gap_visualizations import JobsGapVisualizer
except ImportError:
    print("⚠️ jobs_gap_visualizations module not found. Some visualizations will be skipped.")
    JobsGapVisualizer = None

class MainJobsGapAnalysis:
    """
    Main class for running the complete jobs gap analysis pipeline.
    """
    
    def __init__(self, output_dir="visualizations_jobs", visualizations_to_create=None, 
                 sector_name="Computer Programming And Consultancy", company_size=15, n_occupations=10):
        """
        Initialize the analysis.
        
        Args:
            output_dir (str): Directory to save visualizations
            visualizations_to_create (list): List of visualizations to create. 
                                            Options: ['histogram', 'radar', 'bubble', 'treemap', 'differences', 'dashboard']
                                            If None, all visualizations will be created.
            sector_name (str): Name of the sector to analyze
            company_size (int): Number of rows for company data
            n_occupations (int): Number of top occupations to analyze
        """
        self.analyzer = JobsGapAnalyzer()
        self.output_dir = output_dir
        self.sector_name = sector_name
        self.company_size = company_size
        self.n_occupations = n_occupations
        self.data = None
        self.sector_df = None
        self.my_company_df = None
        self.competition_df = None
        
        # Available visualizations
        self.available_visualizations = {
            'histogram': 'Occupation Distribution Histogram',
            'radar': 'Occupation Radar Plot', 
            'bubble': 'Occupation Bubble Chart',
            'treemap': 'Occupation Treemap',
            'differences': 'Occupation Density Differences',
            'dashboard': 'Comprehensive Analysis Dashboard'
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

    def load_data(self, csv_file_path='../Data/classified_ads/filtered_jobs_classifications_ESCO.csv'):
        """
        Section 1: Load and preprocess data files.
        """
        print("="*70)
        print("📊 SECTION 1: LOADING DATA")
        print("="*70)
        
        try:
            # Load data
            print("Loading data...")
            self.data = self.analyzer.load_data(csv_file_path)
            
            if self.data is not None:
                # Preprocess data
                self.data = self.analyzer.preprocessing()
                
                print("Value counts")
                print(self.data['sectors'].value_counts())
                print(f"\nData columns: {list(self.data.columns)}")
                print(f"Data shape: {self.data.shape}")
                return True
            else:
                print("❌ Failed to load data")
                return False
                
        except Exception as e:
            print(f"⚠️ Could not load from specified path: {e}")
            print("Creating sample data for demonstration...")
            
            # Create sample data for demonstration
            occupation_labels = create_default_occupation_labels()
            sample_data = []
            
            # Create sample jobs data
            for i in range(100):
                occupation = np.random.choice(occupation_labels)
                sector = np.random.choice([self.sector_name, "Other Sector 1", "Other Sector 2"])
                sample_data.append({
                    'source_id': i + 1,
                    'occupations': occupation,
                    'sectors': sector
                })
            
            self.data = pd.DataFrame(sample_data)
            self.analyzer.data = self.data
            print(f"✅ Created sample data with {len(self.data)} rows")
            return True

    def filter_and_split_data(self):
        """
        Section 2: Filter by sector and split into company/competition data.
        """
        print("\n" + "="*70)
        print("🔍 SECTION 2: FILTERING AND SPLITTING DATA")
        print("="*70)
        
        # Get default occupation labels
        occupation_labels = create_default_occupation_labels()
        print(f"Total occupation labels: {len(occupation_labels)}")
        
        # Filter by sector
        print(f"Filtering data for sector: {self.sector_name}")
        self.sector_df = self.analyzer.filter_by_sector(self.sector_name)
        
        if self.sector_df is not None and len(self.sector_df) > 0:
            print(f"\nUnique occupations in filtered data:")
            unique_occupations = self.sector_df['occupations'].unique()
            for occupation in sorted(unique_occupations):
                print(f"  - {occupation}")
            
            print(f"\nOccupation counts:")
            print(self.sector_df['occupations'].value_counts())
            
            # Split into company and competition data
            print(f"\nSplitting data into company ({self.company_size} rows) and competition data...")
            self.my_company_df, self.competition_df = self.analyzer.split_company_competition(
                self.sector_df, self.company_size
            )
            
            if self.my_company_df is not None and self.competition_df is not None:
                print(f"\nFinal shapes:")
                print(f"Company data shape: {self.my_company_df.shape}")
                print(f"Competition data shape: {self.competition_df.shape}")
                return True
            else:
                print("❌ Failed to split data")
                return False
        else:
            print("❌ No data found for the specified sector")
            return False

    def create_individual_visualizations(self):
        """
        Section 3: Create individual visualizations.
        """
        print("\n" + "="*70)
        print("🎨 SECTION 3: CREATING INDIVIDUAL VISUALIZATIONS")
        print("="*70)
        
        if JobsGapVisualizer is None:
            print("⚠️ JobsGapVisualizer not available. Skipping visualizations.")
            return
        
        for viz_type in self.visualizations_to_create:
            if viz_type == 'dashboard':
                continue  # Handle dashboard separately
                
            print(f"\n🎯 Creating {viz_type} visualization...")
            
            try:
                if viz_type == 'histogram':
                    # Basic histogram comparison
                    JobsGapVisualizer.plot_occupation_histogram(
                        self.my_company_df, 
                        self.competition_df, 
                        self.sector_name,
                        figsize=(12, 8),
                        max_occupations=self.n_occupations,
                        selection_method='both'
                    )
                    self._save_matplotlib_figure("01_jobs_histogram")
                    
                elif viz_type == 'radar':
                    # Radar plot
                    radar_data = self.analyzer.create_radar_data()
                    fig = JobsGapVisualizer.create_radar_plot(radar_data)
                    if fig:
                        self._save_plotly_figure(fig, "02_jobs_radar_plot")
                    
                elif viz_type == 'bubble':
                    # Bubble chart
                    bubble_data = self.analyzer.create_bubble_data(self.n_occupations)
                    fig = JobsGapVisualizer.create_bubble_chart(bubble_data, width=1000, height=800)
                    if fig:
                        self._save_plotly_figure(fig, "03_jobs_bubble_chart")
                    
                elif viz_type == 'treemap':
                    # Treemap
                    treemap_data = self.analyzer.create_treemap_data(self.n_occupations)
                    fig = JobsGapVisualizer.create_treemap(treemap_data)
                    if fig:
                        self._save_plotly_figure(fig, "04_jobs_treemap")
                    
                elif viz_type == 'differences':
                    # Density differences
                    JobsGapVisualizer.plot_density_difference_all(
                        self.my_company_df,
                        self.competition_df,
                        self.sector_name,
                        figsize=(12, 8),
                        max_occupations=self.n_occupations,
                        selection_method='both'
                    )
                    self._save_matplotlib_figure("05_jobs_density_differences")
                    
                    # Common occupation density differences
                    JobsGapVisualizer.plot_common_occupation_density_difference(
                        self.my_company_df,
                        self.competition_df,
                        self.sector_name,
                        figsize=(12, 8),
                        max_occupations=self.n_occupations
                    )
                    self._save_matplotlib_figure("06_jobs_common_differences")
                
                print(f"   ✅ {viz_type.title()} visualization completed")
                
            except Exception as e:
                print(f"   ❌ Error creating {viz_type} visualization: {e}")

    def create_dashboard(self):
        """
        Section 4: Create comprehensive dashboard.
        """
        print("\n" + "="*70)
        print("📊 SECTION 4: CREATING COMPREHENSIVE DASHBOARD")
        print("="*70)
        
        if JobsGapVisualizer is None:
            print("⚠️ JobsGapVisualizer not available. Skipping dashboard.")
            return
        
        try:
            # Create the comprehensive analysis dashboard
            JobsGapVisualizer.create_analysis_dashboard(
                self.analyzer, 
                self.sector_name, 
                self.n_occupations
            )
            print("✅ Comprehensive dashboard created!")
            
        except Exception as e:
            print(f"❌ Error creating dashboard: {e}")

    def create_comprehensive_analysis(self):
        """
        Create a comprehensive analysis combining multiple visualizations.
        """
        print("\n" + "="*70)
        print("📈 CREATING COMPREHENSIVE ANALYSIS")
        print("="*70)
        
        # Create a comprehensive figure
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(16, 12))
        fig.suptitle(f'Jobs Gap Analysis - {self.sector_name}', fontsize=16, fontweight='bold')
        
        try:
            # Get occupation distributions
            company_dist, competition_dist = self.analyzer.get_occupation_distributions()
            
            # Plot 1: Company occupation distribution
            if not company_dist.empty:
                company_dist.head(10).plot(kind='bar', ax=ax1)
                ax1.set_title('Company Occupation Distribution (Top 10)')
                ax1.set_xlabel('Occupations')
                ax1.set_ylabel('Count')
                ax1.tick_params(axis='x', rotation=45)
                ax1.grid(True, alpha=0.3)
            
            # Plot 2: Competition occupation distribution
            if not competition_dist.empty:
                competition_dist.head(10).plot(kind='bar', ax=ax2, color='orange')
                ax2.set_title('Competition Occupation Distribution (Top 10)')
                ax2.set_xlabel('Occupations')
                ax2.set_ylabel('Count')
                ax2.tick_params(axis='x', rotation=45)
                ax2.grid(True, alpha=0.3)
            
            # Plot 3: Comparison of common occupations
            common_occupations = set(company_dist.index) & set(competition_dist.index)
            if common_occupations:
                # Normalize distributions for comparison
                company_norm = company_dist / company_dist.sum()
                competition_norm = competition_dist / competition_dist.sum()
                
                common_comparison = pd.DataFrame({
                    'Company': [company_norm.get(occ, 0) for occ in common_occupations],
                    'Competition': [competition_norm.get(occ, 0) for occ in common_occupations]
                }, index=list(common_occupations))
                
                common_comparison.plot(kind='bar', ax=ax3)
                ax3.set_title('Normalized Comparison - Common Occupations')
                ax3.set_xlabel('Occupations')
                ax3.set_ylabel('Normalized Frequency')
                ax3.tick_params(axis='x', rotation=45)
                ax3.legend()
                ax3.grid(True, alpha=0.3)
            
            # Plot 4: Analysis summary
            summary = self.analyzer.get_analysis_summary()
            ax4.text(0.1, 0.9, f"📊 Analysis Summary", fontsize=16, weight='bold', transform=ax4.transAxes)
            
            summary_text = f"""
Sector: {summary.get('sector', 'N/A')}
Company data size: {summary.get('company_data_size', 'N/A')}
Competition data size: {summary.get('competition_data_size', 'N/A')}
Total unique occupations: {summary.get('total_unique_occupations', 'N/A')}
Company unique occupations: {summary.get('company_unique_occupations', 'N/A')}
Competition unique occupations: {summary.get('competition_unique_occupations', 'N/A')}
Common occupations: {summary.get('common_occupations', 'N/A')}

Top Company Occupations:"""
            
            # Add top company occupations
            top_company = summary.get('top_company_occupations', {})
            for i, (occ, count) in enumerate(list(top_company.items())[:5], 1):
                summary_text += f"\n{i}. {occ}: {count}"
            
            ax4.text(0.1, 0.8, summary_text, fontsize=10, transform=ax4.transAxes, 
                    verticalalignment='top', family='monospace')
            ax4.axis('off')
            
        except Exception as e:
            print(f"⚠️ Error in comprehensive analysis: {e}")
            # Create a simple text summary instead
            ax1.text(0.5, 0.5, "Comprehensive analysis\ncould not be created.\nSee individual visualizations.", 
                    ha='center', va='center', transform=ax1.transAxes)
            ax1.axis('off')
            for ax in [ax2, ax3, ax4]:
                ax.axis('off')
        
        plt.tight_layout()
        self._save_matplotlib_figure("comprehensive_jobs_analysis")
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
JOBS GAP ANALYSIS REPORT
========================
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Sector: {self.sector_name}

EXECUTIVE SUMMARY
-----------------
Company data size: {summary.get('company_data_size', 'N/A')}
Competition data size: {summary.get('competition_data_size', 'N/A')}
Total unique occupations: {summary.get('total_unique_occupations', 'N/A')}
Company unique occupations: {summary.get('company_unique_occupations', 'N/A')}
Competition unique occupations: {summary.get('competition_unique_occupations', 'N/A')}
Common occupations: {summary.get('common_occupations', 'N/A')}

TOP COMPANY OCCUPATIONS
-----------------------
"""
        
        top_company = summary.get('top_company_occupations', {})
        for i, (occ, count) in enumerate(top_company.items(), 1):
            report += f"{i}. {occ}: {count}\n"
        
        report += "\nTOP COMPETITION OCCUPATIONS\n"
        report += "---------------------------\n"
        
        top_competition = summary.get('top_competition_occupations', {})
        for i, (occ, count) in enumerate(top_competition.items(), 1):
            report += f"{i}. {occ}: {count}\n"
        
        # Add similarity metrics if available
        similarity_metrics = summary.get('similarity_metrics', {})
        if similarity_metrics:
            report += "\nSIMILARITY METRICS\n"
            report += "------------------\n"
            for metric, value in similarity_metrics.items():
                report += f"{metric}: {value}\n"
        
        # Save report to file
        report_path = os.path.join(self.output_dir, "jobs_gap_analysis_report.txt")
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
        Run the complete jobs gap analysis pipeline.
        """
        try:
            print("🚀 STARTING COMPREHENSIVE JOBS GAP ANALYSIS")
            print("="*70)
            
            # Step 1: Load data
            if not self.load_data():
                print("❌ Data loading failed.")
                return False
            
            # Step 2: Filter and split data
            if not self.filter_and_split_data():
                print("❌ Data filtering/splitting failed.")
                return False
            
            # Step 3: Create visualizations
            if self.visualizations_to_create:
                # Create individual visualizations
                individual_viz = [v for v in self.visualizations_to_create if v != 'dashboard']
                if individual_viz:
                    self.create_individual_visualizations()
                
                # Create dashboard if requested
                if 'dashboard' in self.visualizations_to_create:
                    self.create_dashboard()
            
            # Step 4: Create comprehensive analysis (only if multiple visualizations or specifically requested)
            # Only create comprehensive analysis if:
            # - More than one visualization is requested, OR
            # - Dashboard is requested (which implies comprehensive analysis), OR
            # - All visualizations are being created
            should_create_comprehensive = (
                len(self.visualizations_to_create) > 1 or 
                'dashboard' in self.visualizations_to_create or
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
    Main function to run the jobs gap analysis.
    """
    # Check if running from correct directory
    if not os.path.exists("jobs_gap_analysis.py"):
        print("⚠️ Please run this script from the organizational_skills_recommender/ directory")
        print("   Example: cd organizational_skills_recommender && python main_jobs_gap_analysis.py")
        return
    
    print("🚀 JOBS GAP ANALYSIS SCRIPT")
    print("=" * 50)
    print("\n💡 Usage Examples:")
    print("1. Generate all visualizations:")
    print("   analysis = MainJobsGapAnalysis()")
    print("   analysis.run_complete_analysis()")
    print("\n2. Generate only specific visualizations:")
    print("   analysis = MainJobsGapAnalysis(visualizations_to_create=['histogram', 'radar'])")
    print("   analysis.run_complete_analysis()")
    print("\n3. Available visualization options:")
    print("   ['histogram', 'radar', 'bubble', 'treemap', 'differences', 'dashboard']")
    print("\n" + "=" * 50)
    
    # Create and run analysis with all visualizations by default
    analysis = MainJobsGapAnalysis(output_dir="visualizations_jobs")
    
    # Show which visualizations will be created
    analysis.print_available_visualizations()
    
    # Ask user if they want to proceed
    response = input("\n🤔 Do you want to proceed with all visualizations? (y/n): ").lower().strip()
    
    if response in ['y', 'yes']:
        success = analysis.run_complete_analysis()
        
        if success:
            print("\n✅ Jobs gap analysis completed successfully!")
        else:
            print("\n❌ Jobs gap analysis failed. Check error messages above.")
    else:
        print("\n📝 To run with specific visualizations, modify the script or use:")
        print("   analysis = MainJobsGapAnalysis(visualizations_to_create=['histogram', 'radar'])")
        print("   analysis.run_complete_analysis()")


if __name__ == "__main__":
    main() 