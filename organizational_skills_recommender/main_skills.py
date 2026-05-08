#!/usr/bin/env python3
"""
Main Skills Script for Skills Gap Analysis

This script demonstrates different ways to use the MainSkillsGapAnalysis class
with various visualization options.
"""

from main_skills_gap_analysis import MainSkillsGapAnalysis

def example_all_visualizations():
    """Example: Generate all visualizations."""
    print("🎨 Example 1: Generating ALL visualizations")
    print("=" * 50)
    
    analysis = MainSkillsGapAnalysis(output_dir="../visualizations_all")
    analysis.print_available_visualizations()
    success = analysis.run_complete_analysis()
    
    if success:
        print("✅ All visualizations created successfully!")
    else:
        print("❌ Analysis failed.")

def example_selected_visualizations(selected_viz):
    """Example: Generate specified visualizations.
    
    Args:
        selected_viz (list): List of visualization types to generate
    """
    print(f"\n🎯 Example 2: Generating SELECTED visualizations {selected_viz}")
    print("=" * 60)
    
    analysis = MainSkillsGapAnalysis(
        output_dir="../visualizations_selected", 
        visualizations_to_create=selected_viz
    )
    analysis.print_available_visualizations()
    success = analysis.run_complete_analysis()
    
    if success:
        print("✅ Selected visualizations created successfully!")
    else:
        print("❌ Analysis failed.")

def example_single_visualization():
    """Example: Generate only the bubble chart."""
    print("\n🫧 Example 3: Generating SINGLE visualization (bubble chart)")
    print("=" * 55)
    
    single_viz = ['bubble']
    analysis = MainSkillsGapAnalysis(
        output_dir="../visualizations_bubble", 
        visualizations_to_create=single_viz
    )
    analysis.print_available_visualizations()
    success = analysis.run_complete_analysis()
    
    if success:
        print("✅ Bubble chart created successfully!")
    else:
        print("❌ Analysis failed.")

def example_comparison_visualizations():
    """Example: Generate comparison-focused visualizations."""
    print("\n📊 Example 4: Generating COMPARISON visualizations (differences + unique)")
    print("=" * 65)
    
    comparison_viz = ['differences', 'unique']
    analysis = MainSkillsGapAnalysis(
        output_dir="../visualizations_comparison", 
        visualizations_to_create=comparison_viz
    )
    analysis.print_available_visualizations()
    success = analysis.run_complete_analysis()
    
    if success:
        print("✅ Comparison visualizations created successfully!")
    else:
        print("❌ Analysis failed.")

def list_available_options():
    """Show all available visualization options."""
    print("\n📋 Available Visualization Options:")
    print("=" * 40)
    
    # Create a temporary instance to access the available visualizations
    temp_analysis = MainSkillsGapAnalysis(output_dir="../temp_visualizations")
    
    print("Available options:")
    for key, description in temp_analysis.available_visualizations.items():
        print(f"  • '{key}': {description}")
    
    print("\n💡 Usage Examples:")
    print("1. Single visualization:")
    print("   analysis = MainSkillsGapAnalysis(visualizations_to_create=['histogram'])")
    
    print("\n2. Multiple visualizations:")
    print("   analysis = MainSkillsGapAnalysis(visualizations_to_create=['histogram', 'radar', 'bubble'])")
    
    print("\n3. All visualizations (default):")
    print("   analysis = MainSkillsGapAnalysis()")

def interactive_selection():
    """Allow user to interactively select visualizations."""
    print("\n🎛️ Interactive Visualization Selection")
    print("=" * 40)
    
    # Create a temporary instance to access the available visualizations
    temp_analysis = MainSkillsGapAnalysis()
    available_viz = temp_analysis.available_visualizations
    
    print("Available visualizations:")
    for i, (key, description) in enumerate(available_viz.items(), 1):
        print(f"  {i}. {key}: {description}")
    
    print("\nEnter the numbers of visualizations you want (e.g., 1,3,5) or 'all' for all:")
    user_input = input("Your selection: ").strip().lower()
    
    if user_input == 'all':
        selected_viz = list(available_viz.keys())
    else:
        try:
            # Parse user input
            indices = [int(x.strip()) for x in user_input.split(',')]
            viz_keys = list(available_viz.keys())
            selected_viz = [viz_keys[i-1] for i in indices if 1 <= i <= len(viz_keys)]
        except (ValueError, IndexError):
            print("❌ Invalid input. Using all visualizations.")
            selected_viz = list(available_viz.keys())
    
    if not selected_viz:
        print("❌ No valid visualizations selected. Using all visualizations.")
        selected_viz = list(available_viz.keys())
    
    print(f"\n✅ Selected visualizations: {selected_viz}")
    
    # Create and run analysis
    analysis = MainSkillsGapAnalysis(
        output_dir="../visualizations_interactive",
        visualizations_to_create=selected_viz
    )
    
    analysis.print_available_visualizations()
    
    proceed = input("\n🚀 Proceed with analysis? (y/n): ").lower().strip()
    if proceed in ['y', 'yes']:
        success = analysis.run_complete_analysis()
        
        if success:
            print("✅ Interactive analysis completed successfully!")
        else:
            print("❌ Analysis failed.")
    else:
        print("📋 Analysis cancelled.")

def custom_selection_example():
    """Example: Allow user to specify custom visualization selection."""
    print("\n🛠️ Example 5: Custom Visualization Selection")
    print("=" * 50)
    
    # Show available options
    temp_analysis = MainSkillsGapAnalysis()
    print("Available visualizations:")
    for key, description in temp_analysis.available_visualizations.items():
        print(f"  • {key}: {description}")
    
    # Get user input
    print("\nEnter visualizations separated by commas (e.g., histogram,radar,bubble):")
    user_input = input("Your selection: ").strip()
    
    if user_input:
        # Parse user input
        selected_viz = [viz.strip() for viz in user_input.split(',')]
        
        # Validate selections
        available_options = list(temp_analysis.available_visualizations.keys())
        valid_selections = [viz for viz in selected_viz if viz in available_options]
        invalid_selections = [viz for viz in selected_viz if viz not in available_options]
        
        if invalid_selections:
            print(f"⚠️ Invalid selections ignored: {invalid_selections}")
        
        if valid_selections:
            print(f"✅ Valid selections: {valid_selections}")
            example_selected_visualizations(valid_selections)
        else:
            print("❌ No valid selections. Please try again.")
    else:
        print("❌ No selections provided.")

def show_all_default_selection_options():
    """Show all possible combinations for default_selection parameter."""
    print("\n📋 ALL POSSIBLE DEFAULT_SELECTION OPTIONS")
    print("=" * 50)
    
    # Get available visualizations
    temp_analysis = MainSkillsGapAnalysis()
    available_viz = temp_analysis.available_visualizations
    
    print("🎯 Single Visualization Options:")
    for key, description in available_viz.items():
        print(f"   default_selection = ['{key}']  # {description}")
    
    print("\n🎯 Popular Combination Options:")
    combinations = [
        (['histogram', 'radar'], "Basic Overview - Distribution + Comparison"),
        (['bubble', 'treemap'], "Visual Impact - Interactive Charts"),
        (['differences', 'unique'], "Gap Analysis - Focus on Differences"),
        (['histogram', 'differences'], "Quick Analysis - Distribution + Gaps"),
        (['radar', 'bubble', 'treemap'], "Presentation Ready - All Interactive"),
        (['histogram', 'radar', 'differences'], "Comprehensive Overview"),
        (['bubble', 'differences', 'unique'], "Detailed Gap Analysis"),
        (['histogram', 'bubble', 'differences', 'unique'], "Complete Analysis (no radar/treemap)"),
    ]
    
    for combo, description in combinations:
        print(f"   default_selection = {combo}")
        print(f"     # {description}")
        print()
    
    print("🎯 Complete Set:")
    all_viz = list(available_viz.keys())
    print(f"   default_selection = {all_viz}")
    print("     # All available visualizations")

def example_all_default_selections():
    """Example: Run through various default selection combinations."""
    print("\n🎨 Example: TESTING ALL DEFAULT SELECTION OPTIONS")
    print("=" * 60)
    
    # Define all possible meaningful combinations
    selection_options = {
        "Single - Histogram": ['histogram'],
        "Single - Radar": ['radar'],
        "Single - Bubble": ['bubble'],
        "Single - Treemap": ['treemap'],
        "Single - Differences": ['differences'],
        "Single - Unique": ['unique'],
        "Basic Overview": ['histogram', 'radar'],
        "Visual Impact": ['bubble', 'treemap'],
        "Gap Analysis": ['differences', 'unique'],
        "Quick Analysis": ['histogram', 'differences'],
        "Interactive Charts": ['radar', 'bubble', 'treemap'],
        "Comprehensive": ['histogram', 'radar', 'differences'],
        "Complete Analysis": ['histogram', 'bubble', 'differences', 'unique'],
        "All Visualizations": ['histogram', 'radar', 'bubble', 'treemap', 'differences', 'unique']
    }
    
    print("Available default_selection combinations:")
    for i, (name, selection) in enumerate(selection_options.items(), 1):
        print(f"{i:2d}. {name}: {selection}")
    
    print("\nSelect a combination to run (1-{}) or 'all' to see examples:".format(len(selection_options)))
    user_choice = input("Your choice: ").strip().lower()
    
    if user_choice == 'all':
        print("\n🔍 Here are the example calls for each combination:")
        for name, selection in selection_options.items():
            print(f"\n# {name}")
            print(f"default_selection = {selection}")
            print(f"example_selected_visualizations(default_selection)")
    else:
        try:
            choice_idx = int(user_choice) - 1
            if 0 <= choice_idx < len(selection_options):
                name, selection = list(selection_options.items())[choice_idx]
                print(f"\n✅ Running: {name}")
                print(f"   Selection: {selection}")
                example_selected_visualizations(selection)
            else:
                print("❌ Invalid choice number.")
        except ValueError:
            print("❌ Please enter a valid number or 'all'.")

def main():
    """Main function to run examples."""
    print("🎨 SKILLS GAP ANALYSIS - USAGE EXAMPLES")
    print("=" * 50)
    
    print("\nSelect an example to run:")
    print("1. Generate ALL visualizations")
    print("2. Generate SELECTED visualizations (histogram + radar)")
    print("3. Generate SINGLE visualization (bubble chart)")
    print("4. Generate COMPARISON visualizations (differences + unique)")
    print("5. List available options")
    print("6. Interactive selection")
    print("7. Custom selection example")
    print("8. Show all default_selection options")
    print("9. Test all default_selection combinations")
    print("0. Exit")
    
    # Set the choice directly instead of using input
    choice = '1'  # Running option 2 by default
    
    if choice == '0':
        print("👋 Goodbye!")
    elif choice == '1':
        example_all_visualizations()
    elif choice == '2':
        # DEFAULT SELECTION OPTIONS - Choose any combination:
        
        # 🎯 SINGLE VISUALIZATION OPTIONS:
        # default_selection = ['histogram']    # Skills Distribution Histogram
        # default_selection = ['radar']        # Skills Radar Plot
        # default_selection = ['bubble']       # Skills Bubble Chart
        # default_selection = ['treemap']      # Skills Treemap
        # default_selection = ['differences']  # Skills Weight Differences
        # default_selection = ['unique']       # Unique Skills Analysis
        
        # 🎯 POPULAR COMBINATIONS:
        # default_selection = ['histogram', 'radar']              # Basic Overview
        # default_selection = ['bubble', 'treemap']               # Visual Impact
        # default_selection = ['differences', 'unique']           # Gap Analysis
        # default_selection = ['histogram', 'differences']        # Quick Analysis
        # default_selection = ['radar', 'bubble', 'treemap']      # Presentation Ready
        # default_selection = ['histogram', 'radar', 'differences']  # Comprehensive
        # default_selection = ['bubble', 'differences', 'unique'] # Detailed Gap Analysis
        
        # 🎯 COMPLETE SET:
        # default_selection = ['histogram', 'radar', 'bubble', 'treemap', 'differences', 'unique']  # All
        
        # Currently using:
        default_selection = ['differences']  # Basic Overview
        
        print(f"\n💡 Current default_selection: {default_selection}")
        print("💡 See option 8 to view all possible combinations")
        
        # Create analysis with output directory outside of organizational_skills_recommender
        analysis = MainSkillsGapAnalysis(
            output_dir="../visualizations_selected", 
            visualizations_to_create=default_selection
        )
        analysis.print_available_visualizations()
        success = analysis.run_complete_analysis()
        
        if success:
            print("✅ Selected visualizations created successfully!")
        else:
            print("❌ Analysis failed.")
            
    elif choice == '3':
        example_single_visualization()
    elif choice == '4':
        example_comparison_visualizations()
    elif choice == '5':
        list_available_options()
    elif choice == '6':
        interactive_selection()
    elif choice == '7':
        custom_selection_example()
    elif choice == '8':
        show_all_default_selection_options()
    elif choice == '9':
        example_all_default_selections()
    else:
        print("❌ Invalid choice. Please select 0-9.")

if __name__ == "__main__":
    main() 