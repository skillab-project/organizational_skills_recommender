# Skills Gap Analysis - Visualization Options

This guide explains how to use the modified `main_skills_gap_analysis.py` script to generate specific visualizations instead of creating all of them automatically.

## Available Visualizations

The script supports 6 different types of visualizations:

| Option | Description |
|--------|-------------|
| `histogram` | Skills Distribution Histogram |
| `radar` | Skills Radar Plot |
| `bubble` | Skills Bubble Chart |
| `treemap` | Skills Treemap |
| `differences` | Skills Weight Differences |
| `unique` | Unique Skills Analysis |

## Usage Examples

### 1. Generate All Visualizations (Default Behavior)

```python
from main_skills_gap_analysis import MainSkillsGapAnalysis

# This will create all 6 visualizations
analysis = MainSkillsGapAnalysis(output_dir="visualizations")
analysis.run_complete_analysis()
```

### 2. Generate Specific Visualizations

```python
# Generate only histogram and radar plot
analysis = MainSkillsGapAnalysis(
    output_dir="visualizations_selected",
    visualizations_to_create=['histogram', 'radar']
)
analysis.run_complete_analysis()
```

### 3. Generate Single Visualization

```python
# Generate only the bubble chart
analysis = MainSkillsGapAnalysis(
    output_dir="visualizations_bubble",
    visualizations_to_create=['bubble']
)
analysis.run_complete_analysis()
```

### 4. Generate Comparison-Focused Visualizations

```python
# Generate only analysis and comparison visualizations
analysis = MainSkillsGapAnalysis(
    output_dir="visualizations_comparison",
    visualizations_to_create=['differences', 'unique']
)
analysis.run_complete_analysis()
```

## Quick Start Examples

### Using the Example Script

Run the example script to see different usage patterns:

```bash
cd organizational_skills_recommender
python example_usage.py
```

This will show you:
- Example 1: All visualizations
- Example 2: Selected visualizations (histogram + radar)
- Example 3: Single visualization (bubble chart)
- Example 4: Comparison visualizations (differences + unique)
- Interactive selection mode

### Using the Main Script

Run the main script directly:

```bash
cd organizational_skills_recommender
python main_skills_gap_analysis.py
```

This will:
1. Show available visualization options
2. Ask if you want to proceed with all visualizations
3. Generate the selected visualizations

## Programmatic Usage

### Check Available Visualizations

```python
analysis = MainSkillsGapAnalysis()
analysis.print_available_visualizations()
```

### Custom Selection Logic

```python
# Define your custom logic
def get_user_visualizations():
    user_choice = input("Which visualizations? (histogram,radar,bubble): ")
    return user_choice.split(',')

selected_viz = get_user_visualizations()
analysis = MainSkillsGapAnalysis(
    output_dir="custom_viz",
    visualizations_to_create=selected_viz
)
analysis.run_complete_analysis()
```

## Output Structure

Each visualization is saved with a descriptive filename:

```
visualizations/
├── 01_skills_histogram.png
├── 02_skills_radar_plot.html (and .png if kaleido available)
├── 03_skills_bubble_chart.html (and .png if kaleido available)
├── 04_skills_treemap.html (and .png if kaleido available)
├── 05_skills_weight_differences.png
├── 06_unique_skills_analysis.png
├── 07_comprehensive_analysis.png
└── skills_gap_analysis_report.txt
```

## Error Handling

The script validates visualization options:

```python
# This will raise a ValueError
analysis = MainSkillsGapAnalysis(
    visualizations_to_create=['invalid_option']
)
# ValueError: Invalid visualizations: ['invalid_option']. 
# Available options: ['histogram', 'radar', 'bubble', 'treemap', 'differences', 'unique']
```

## Tips

1. **Performance**: If you only need specific visualizations, selecting fewer options will run faster
2. **File Size**: Plotly visualizations (radar, bubble, treemap) create both HTML and PNG files
3. **Dependencies**: PNG export for Plotly requires the `kaleido` package
4. **Memory**: Large datasets may benefit from generating visualizations one at a time

## Common Use Cases

### Quick Overview
```python
# Just histogram and differences for quick analysis
analysis = MainSkillsGapAnalysis(
    visualizations_to_create=['histogram', 'differences']
)
```

### Detailed Analysis
```python
# All visualizations for comprehensive analysis
analysis = MainSkillsGapAnalysis()  # Default: all visualizations
```

### Presentation Ready
```python
# Professional visualizations for presentations
analysis = MainSkillsGapAnalysis(
    visualizations_to_create=['radar', 'bubble', 'treemap']
)
```

### Comparison Focus
```python
# Focus on skill gaps and differences
analysis = MainSkillsGapAnalysis(
    visualizations_to_create=['differences', 'unique']
)
``` 