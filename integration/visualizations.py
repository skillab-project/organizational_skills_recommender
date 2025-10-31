"""
Visualization functions for skills comparison analysis.

This module provides functions to create various visualizations comparing
skills between different datasets (e.g., company vs competition).
"""

import pandas as pd
import numpy as np
import os
from typing import Dict, List
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.graph_objects as go
import plotly.express as px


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

