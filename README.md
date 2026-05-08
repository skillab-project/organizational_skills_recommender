# Organizational Skills Recommender

A comprehensive framework for analyzing skills and jobs gaps in the labor market using data analysis, machine learning, and Large Language Model (LLM) inference techniques. This project provides tools to compare job market distributions between companies and sectors, analyze skill requirements, and classify occupations and sectors using advanced AI models. The system serves as an organizational skills recommender to help companies identify skill gaps and optimize their workforce capabilities.

## Table of Contents

1. [Requirements](#requirements)
2. [Project Structure](#project-structure)
3. [Main Analysis Notebooks](#main-analysis-notebooks)
4. [Core Analysis Modules](#core-analysis-modules)
5. [Visualization Modules](#visualization-modules)
6. [LLM Inference System](#llm-inference-system)
7. [Data Files](#data-files)
8. [Installation and Setup](#installation-and-setup)
9. [Usage](#usage)

## Requirements

The project requires the following Python packages:

```txt
pandas>=1.3.0
numpy>=1.21.0
matplotlib>=3.4.0
seaborn>=0.11.0
plotly>=5.0.0
opencv-python>=4.5.0
jupyter>=1.0.0
ipywidgets>=7.6.0
```

Additional requirements for LLM inference:
- `torch>=1.9.0`
- `transformers>=4.20.0`
- `openai` (for GPT API access)
- GPU support recommended for local LLM inference

## Project Structure

The `organizational_skills_recommender/` directory contains all the main analysis and visualization modules:

```
organizational_skills_recommender/
├── jobs_gap_analysis_notebook.ipynb      # Main jobs analysis notebook
├── skills_gap_analysis_notebook.ipynb    # Main skills analysis notebook
├── main_jobs_gap_analysis.py            # Jobs gap analysis main script
├── main_skills_gap_analysis.py          # Skills gap analysis main script
├── main_jobs.py                         # Jobs analysis usage examples
├── main_skills.py                       # Skills analysis usage examples
├── jobs_gap_analysis.py                 # Jobs gap analysis core module
├── skills_gap_analysis.py               # Skills gap analysis core module
├── jobs_gap_visualizations.py           # Jobs visualization module
├── skills_gap_visualizations.py         # Skills visualization module
├── main_llm_inference.py                # LLM inference engine
├── zero_shot_llm_classifier.py          # Zero-shot classification setup
├── README_visualization_options.md      # Visualization configuration guide
├── sample_merged_skills.csv             # Sample skills data
└── sample_skills_data.csv              # Sample skills dataset
```

## Main Analysis Notebooks

### 1. `jobs_gap_analysis_notebook.ipynb`

**Primary notebook for jobs gap analysis** - This comprehensive notebook demonstrates the complete Jobs GAP Analysis workflow using modular Python scripts. It compares occupation distributions between company data and sector competition data.

**Key Features:**
- **Data Loading & Preprocessing**: Merges multiple job data files and preprocesses them for analysis
- **Sector Filtering**: Filters jobs by specific sectors (e.g., "Computer Programming And Consultancy")
- **Company vs Competition Analysis**: Splits data into company and competition datasets for comparison
- **Occupation Distribution Analysis**: Analyzes and compares occupation frequencies
- **Multiple Visualizations**: Generates histograms, radar plots, bubble charts, and treemaps
- **Statistical Similarity Metrics**: Calculates similarity between distributions
- **Interactive Dashboards**: Creates comprehensive analysis dashboards

**Workflow:**
1. Load and merge filtered job files
2. Configure analysis parameters (sector, company size, number of occupations)
3. Filter data by sector and occupation labels
4. Split into company and competition datasets
5. Generate multiple visualization types
6. Calculate similarity metrics and analysis summaries

### 2. `skills_gap_analysis_notebook.ipynb`

**Primary notebook for skills gap analysis** - Performs comprehensive skills gap analysis between job advertisements and sector averages, including data loading, preprocessing, and multiple visualization techniques.

**Key Features:**
- **Advanced Data Loading**: Supports loading multiple file types with different levels (K, S, T types with various levels)
- **Sophisticated Data Merging**: Advanced concatenation methods with proper suffix handling for overlapping columns
- **Skills Comparison**: Compares individual job ads against sector averages
- **ESCO Skills Mapping**: Integration with ESCO (European Skills, Competences, Qualifications and Occupations) classification
- **Multiple Visualization Types**: Histograms, radar plots, bubble charts, treemaps, and comprehensive analyses
- **Skills Probability Analysis**: Analyzes probability differences between job ads and sector data
- **Unique Skills Detection**: Identifies skills unique to job ads vs sector averages

**Workflow:**
1. Load filtered job files with flexible type/level specifications
2. Merge multiple datasets using advanced concatenation
3. Process and normalize skills data
4. Compare job ad skills against sector averages
5. Generate comprehensive visualizations and analyses
6. Provide detailed summary reports

## Main Analysis Scripts

### Ready-to-Use Analysis Scripts

The project now includes **main analysis scripts** that provide a streamlined, programmatic way to run complete analyses with customizable visualization options. These scripts complement the notebooks and offer a more automated approach.

### 1. `main_jobs_gap_analysis.py`

**Complete jobs gap analysis pipeline script**

**Key Features:**
- **`MainJobsGapAnalysis` Class**: Complete analysis pipeline in a single class
- **Configurable Parameters**: Sector name, company size, number of occupations to analyze
- **Multiple Visualization Options**: Choose which visualizations to generate
- **Automatic File Saving**: All plots and reports saved automatically (no interactive display)
- **Comprehensive Reporting**: Detailed text reports with analysis summaries

**Available Visualizations:**
- `histogram`: Occupation Distribution Histogram
- `radar`: Occupation Radar Plot
- `bubble`: Occupation Bubble Chart
- `treemap`: Occupation Treemap
- `differences`: Occupation Density Differences
- `dashboard`: Comprehensive Analysis Dashboard

**Usage Example:**
```python
from main_jobs_gap_analysis import MainJobsGapAnalysis

# All visualizations
analysis = MainJobsGapAnalysis()
analysis.run_complete_analysis()

# Selected visualizations
analysis = MainJobsGapAnalysis(
    output_dir="my_analysis",
    visualizations_to_create=['histogram', 'differences'],
    sector_name="Computer Programming And Consultancy",
    company_size=15,
    n_occupations=10
)
analysis.run_complete_analysis()
```

### 2. `main_skills_gap_analysis.py`

**Complete skills gap analysis pipeline script**

**Key Features:**
- **`MainSkillsGapAnalysis` Class**: Complete skills analysis pipeline
- **Advanced Data Loading**: Supports complex file type/level specifications
- **Flexible Visualization Selection**: Choose specific visualization types
- **ESCO Integration**: Automatic ESCO skills mapping when available
- **Comprehensive Analysis**: Multi-plot comprehensive analysis
- **Automated Reporting**: Detailed text summaries and metrics

**Available Visualizations:**
- `histogram`: Skills Distribution Histogram
- `radar`: Skills Radar Plot
- `bubble`: Skills Bubble Chart
- `treemap`: Skills Treemap
- `differences`: Skills Weight Differences
- `unique`: Unique Skills Analysis

**Usage Example:**
```python
from main_skills_gap_analysis import MainSkillsGapAnalysis

# All visualizations
analysis = MainSkillsGapAnalysis(output_dir="skills_analysis")
analysis.run_complete_analysis()

# Selected visualizations
analysis = MainSkillsGapAnalysis(
    output_dir="custom_skills_analysis",
    visualizations_to_create=['differences', 'unique']
)
analysis.run_complete_analysis()
```

### 3. `main_jobs.py` & `main_skills.py`

**Usage example scripts with multiple configuration options**

These scripts demonstrate various ways to use the main analysis classes with different visualization combinations and parameters.

**`main_jobs.py` Features:**
- **11 different usage examples** including all visualizations, selected combinations, and sector-specific analyses
- **Interactive selection mode** for choosing visualizations
- **Sector-specific analysis examples** with different parameters
- **Comprehensive documentation** of all possible visualization combinations

**`main_skills.py` Features:**
- **10 different usage examples** covering all visualization scenarios
- **Custom selection examples** with validation
- **Default selection option templates** for common use cases
- **Interactive modes** for dynamic configuration

**Quick Start Example:**
```bash
cd organizational_skills_recommender
python main_jobs.py     # Runs jobs gap analysis with pre-configured settings
python main_skills.py   # Runs skills gap analysis with pre-configured settings
```

### Key Advantages of Main Scripts

1. **No Interactive Display**: All plots are saved to files instead of being displayed interactively
2. **Batch Processing**: Run complete analyses programmatically
3. **Flexible Configuration**: Easy to customize parameters and visualization sets
4. **Consistent Output**: Standardized file naming and organization
5. **Production Ready**: Suitable for automated workflows and batch processing
6. **Error Handling**: Robust error handling with graceful fallbacks
7. **Progress Tracking**: Clear progress indicators and success/failure reporting

## Core Analysis Modules

### `jobs_gap_analysis.py`

**Core module for jobs market gap analysis**

**Main Classes:**
- **`jobs_file_merger`**: Handles loading and merging of multiple job data files
  - `load_data()`: Loads Excel files matching specified patterns
  - `concat_jobs()`: Concatenates job dataframes with conflict resolution

- **`JobsGapAnalyzer`**: Main analysis engine for job market gaps
  - `load_data()`: Loads and preprocesses job data from CSV
  - `filter_by_sector()`: Filters jobs by sector and occupation labels
  - `split_company_competition()`: Splits data into company vs competition datasets
  - `get_occupation_distributions()`: Calculates occupation frequency distributions
  - `create_radar_data()`, `create_bubble_data()`, `create_treemap_data()`: Data preparation for visualizations
  - `calculate_histogram_similarity()`: Computes similarity metrics between distributions
  - `get_analysis_summary()`: Provides comprehensive analysis summaries

**Key Features:**
- Smart text processing with `smart_title()` method
- Flexible data splitting with customizable company sizes
- Multiple similarity metrics (histogram intersection, correlation, earth mover's distance)
- Support for different occupation label sets

### `skills_gap_analysis.py`

**Core module for skills gap analysis**

**Main Class:**
- **`SkillsGapAnalyzer`**: Comprehensive skills analysis engine

**Key Methods:**
- **Data Loading**:
  - `load_filtered_jobs_files()`: Advanced file loading with flexible type/level specifications
  - `load_merged_data()`: Loads pre-merged skills data
  - `merge_loaded_files()`: Sophisticated merging with multiple methods (concat, outer_join, advanced_concat)

- **Data Processing**:
  - `aggregate_skills_data()`: Aggregates skills data across multiple entries
  - `normalize_and_sort_data()`: Normalizes and sorts skills by importance
  - `process_skills_data()`: Complete skills data processing pipeline
  - `load_esco_mapping()`: Loads ESCO skills classification mapping

- **Analysis**:
  - `compare_skills()`: Compares job ad skills against sector averages
  - `get_top_skills_data()`: Extracts top skills for analysis
  - `get_analysis_summary()`: Comprehensive analysis summaries

**Advanced Features:**
- Support for multiple file categories (level, whole, filtered)
- ESCO classification integration
- Advanced concatenation with suffix handling for overlapping columns
- Flexible skill normalization and sorting algorithms

## Visualization Modules

### `jobs_gap_visualizations.py`

**Visualization module for jobs gap analysis**

**Main Classes:**
- **`JobsGapVisualizer`**: Creates various job market visualizations
- **`SkillsGapVisualizer`**: Skills-focused visualizations within jobs context

**Visualization Types:**
- **Histograms**: `plot_occupation_histogram()` - Distribution comparisons with multiple selection methods
- **Radar Plots**: `create_radar_plot()` - Multi-dimensional occupation comparisons (returns Plotly figure)
- **Bubble Charts**: `create_bubble_chart()` - Interactive occupation distributions (returns Plotly figure)
- **Treemaps**: `create_treemap()` - Hierarchical occupation visualization (returns Plotly figure)
- **Density Difference Plots**: Various methods for showing occupation density differences
- **Combined Analysis Dashboards**: `create_analysis_dashboard()` - Comprehensive multi-plot dashboards

**Note**: All visualization methods now save figures to files automatically instead of displaying them interactively. Plotly methods return figure objects that can be saved by calling scripts.

### `skills_gap_visualizations.py`

**Specialized visualization module for skills gap analysis**

**Main Class:**
- **`SkillsGapVisualizer`**: Comprehensive skills visualization toolkit

**Visualization Methods:**
- **Skills Histograms**: `plot_skills_histogram()` - Skills distribution comparisons
- **Radar Plots**: `create_skills_radar_plot()` - Multi-dimensional skills comparisons (returns Plotly figure)
- **Bubble Charts**: `create_skills_bubble_chart()` - Interactive skills distributions (returns Plotly figure)
- **Treemaps**: `create_skills_treemap()` - Hierarchical skills visualization (returns Plotly figure)
- **Common Skills Analysis**: `plot_common_skills_comparison()` - Shared skills analysis
- **Unique Skills Detection**: `plot_unique_skills()` - Skills unique to each dataset
- **Weight Differences**: `plot_skills_weight_differences()` - Skills importance differences

**Note**: All visualization methods save figures to files automatically. Plotly methods return figure objects for programmatic saving.

**Utility Functions:**
- `prepare_skills_data_for_visualization()`: Data preparation for visualizations
- `print_skills_summary()`: Textual summaries of skills analysis

## LLM Inference System

### `main_llm_inference.py`

**Advanced LLM inference engine for occupation and sector classification**

**Core Components:**

**`LLMInference` Class:**
- **Model Loading**: `load_model_from_pretrained_pipeline()` - Supports various LLM models with quantization
- **Text Generation**: `model_generate_pipeline()` - Handles inference with customizable parameters
- **Chat Formatting**: `format_chat()` - Formats prompts for chat-based models

**Supported Models:**
- Meta-Llama models (Llama-3, Llama-3.1, Llama-3.2)
- Mistral models (Mistral-7B)
- OpenAI GPT models (via API)
- DeepSeek models
- Qwen models

**Key Features:**
- **Quantization Support**: 4-bit quantization for memory efficiency
- **GPU Optimization**: Automatic device mapping and CUDA support
- **Prompt Engineering**: Sophisticated prompts with examples for occupation/sector classification
- **Output Processing**: `process_output_llms()` - Regex-based extraction of classification labels
- **Error Handling**: Robust error handling for failed extractions

**Classification System:**
- **Occupational Labels**: 39 predefined IT/tech occupation categories
- **Sector Labels**: 20+ industry sectors for comprehensive classification
- **Few-Shot Learning**: Uses detailed examples to guide classification
- **Standardized Output**: Consistent format for occupational and sector labels

**Usage:**
```bash
# Example usage with different models
CUDA_VISIBLE_DEVICES=1 python main_llm_inference.py --model_name meta-llama/Meta-Llama-3-8B-Instruct --use_quantization True
CUDA_VISIBLE_DEVICES=1 python main_llm_inference.py --model_name meta-llama/Llama-3.2-1B-Instruct --use_quantization True
```

### `zero_shot_llm_classifier.py`

**Zero-shot classification setup module**

**Purpose:**
- Provides basic setup for zero-shot classification using transformer models
- Configures pipeline for text generation tasks
- Serves as entry point for quick classification experiments

**Features:**
- Pre-configured pipeline setup
- Support for Meta-Llama models
- Automatic device mapping for GPU acceleration
- Basic text generation pipeline for classification tasks

**Current Implementation:**
- Uses Meta-Llama-3-8B model as default
- Configured for text generation with optimized parameters
- Supports both CPU and GPU inference

## Data Files

### Sample Data Files

- **`sample_merged_skills.csv`**: Example of merged skills data across multiple job postings
- **`sample_skills_data.csv`**: Sample skills dataset for testing and demonstration

### Data Structure

The project works with job data containing:
- **Job Information**: titles, descriptions, source IDs
- **Skills Data**: binary or weighted skills matrices
- **Classification Data**: occupation and sector labels
- **Metadata**: company information, posting dates, etc.

## Installation and Setup

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd organizational_skills_recommender
   ```

2. **Install requirements:**
   ```bash
   pip install -r requirements.txt
   ```

3. **For LLM inference, install additional dependencies:**
   ```bash
   pip install torch transformers openai
   ```

4. **Set up data directory:**
   ```bash
   mkdir -p Data/filtered_jobs
   # Place your data files in the Data directory
   ```

## Usage

### Quick Start with Main Scripts (Recommended)

**For automated, production-ready analysis:**

1. **Jobs Gap Analysis:**
   ```bash
   cd src
   python main_jobs.py
   ```
   This runs a complete jobs gap analysis with pre-configured settings and saves all results to files.

2. **Skills Gap Analysis:**
   ```bash
   cd src
   python main_skills.py
   ```
   This runs a complete skills gap analysis with pre-configured settings and saves all results to files.

### Programmatic Usage

**Jobs Gap Analysis:**
```python
from main_jobs_gap_analysis import MainJobsGapAnalysis

# Quick analysis with all visualizations
analysis = MainJobsGapAnalysis(output_dir="my_jobs_analysis")
success = analysis.run_complete_analysis()

# Custom analysis with specific visualizations
analysis = MainJobsGapAnalysis(
    output_dir="custom_analysis",
    visualizations_to_create=['differences', 'histogram'],
    sector_name="Information Service Activities",
    company_size=20,
    n_occupations=8
)
success = analysis.run_complete_analysis()
```

**Skills Gap Analysis:**
```python
from main_skills_gap_analysis import MainSkillsGapAnalysis

# Quick analysis with all visualizations
analysis = MainSkillsGapAnalysis(output_dir="my_skills_analysis")
success = analysis.run_complete_analysis()

# Custom analysis with specific visualizations
analysis = MainSkillsGapAnalysis(
    output_dir="custom_skills_analysis",
    visualizations_to_create=['differences', 'unique']
)
success = analysis.run_complete_analysis()
```

### Notebook-Based Analysis (Interactive)

**For exploratory analysis and learning:**

1. **Open the main jobs analysis notebook:**
   ```bash
   jupyter notebook organizational_skills_recommender/jobs_gap_analysis_notebook.ipynb
   ```

2. **Configure your analysis parameters:**
   - Set the sector name (e.g., 'Computer Programming And Consultancy')
   - Define company size for comparison
   - Specify number of top occupations to analyze

3. **Run the analysis:**
   - The notebook will guide you through data loading, preprocessing, and visualization

**Skills Analysis:**

1. **Open the main skills analysis notebook:**
   ```bash
   jupyter notebook organizational_skills_recommender/skills_gap_analysis_notebook.ipynb
   ```

2. **Configure file loading:**
   - Specify file types and levels to load
   - Choose merging method (concat, outer_join, advanced_concat)

3. **Run the analysis:**
   - Compare job ad skills against sector averages
   - Generate comprehensive visualizations and reports

### LLM Classification

1. **For local LLM inference:**
   ```bash
   cd src
   python main_llm_inference.py --model_name meta-llama/Meta-Llama-3-8B-Instruct --use_quantization True
   ```

2. **For GPT API classification:**
   - Set your OpenAI API key in the script
   - Use `--model_name gpt` parameter

### Custom Analysis

Use the modular components to create custom analyses:

```python
from jobs_gap_analysis import JobsGapAnalyzer
from jobs_gap_visualizations import JobsGapVisualizer

# Initialize analyzer
analyzer = JobsGapAnalyzer()

# Load and analyze data
data = analyzer.load_data('path/to/your/data.csv')
sector_data = analyzer.filter_by_sector('Your Sector Name')

# Create visualizations
visualizer = JobsGapVisualizer()
visualizer.create_analysis_dashboard(analyzer, 'Your Sector Name')
```

### Visualization Configuration

For detailed information about all available visualization options and configuration examples, see:
- **`organizational_skills_recommender/README_visualization_options.md`**: Comprehensive guide to visualization configuration
- Contains examples for all possible visualization combinations
- Explains how to customize analysis parameters
- Provides templates for common use cases

## Sample Visualizations

The project generates various types of insightful visualizations to analyze skills and jobs gaps. Here are two key examples:

### 1. Jobs Gap Analysis: Density Difference Plot

The `JobsGapVisualizer.plot_density_difference_all()` method creates a comprehensive view of occupation density differences between your company and the competition:

```python
from jobs_gap_visualizations import JobsGapVisualizer

# Create density difference plot
JobsGapVisualizer.plot_density_difference_all(
    my_company_df=company_data,
    competition_df=sector_competition_data,
    sector_name="Computer Programming And Consultancy",
    max_occupations=15,
    selection_method='both'
)
```

**What this plot shows:**
- **Gray bars**: Density difference (Company - Competition) for each occupation
- **Blue dots**: Company density for each occupation
- **Red dots**: Competition/sector density for each occupation
- **Positive values**: Occupations where your company has higher representation than the sector average
- **Negative values**: Occupations where your company is underrepresented compared to the sector

This visualization helps identify:
- Occupations where your company has competitive advantage (positive differences)
- Skill gaps where competitors are stronger (negative differences)
- Overall market positioning within your sector

### 2. Skills Gap Analysis: Skills Weight Differences

The `SkillsGapVisualizer.plot_skills_weight_differences()` method visualizes the importance differences of skills between job advertisements and sector averages:

```python
from skills_gap_visualizations import SkillsGapVisualizer
from skills_gap_analysis import SkillsGapAnalyzer

# Analyze skills and create comparison data
analyzer = SkillsGapAnalyzer()
# ... load and process data ...
comparison_data = analyzer.compare_skills(n_skills=10)

# Create skills weight differences plot
SkillsGapVisualizer.plot_skills_weight_differences(
    comparison_data=comparison_data,
    figsize=(12, 8)
)
```

**What this plot shows:**
- **Blue bars**: Weight/importance difference (Job Ad - Sector Average) for each skill
- **Red dots**: Skill weights in your specific job advertisement
- **Green dots**: Skill weights in the sector average
- **Positive differences**: Skills that are more emphasized in your job ad than typical sector positions
- **Negative differences**: Skills that are less emphasized in your job ad compared to the sector norm

This visualization helps identify:
- Skills that are uniquely important to your specific position
- Skills gaps where the sector emphasizes certain competencies more than your job posting
- Alignment between your job requirements and market standards
- Opportunities to adjust job descriptions to better match or differentiate from market trends

### 3. Additional Visualization Types

The framework also provides:

**Jobs Gap Analysis:**
- **Histogram comparisons**: Side-by-side occupation distributions
- **Radar plots**: Multi-dimensional occupation comparisons
- **Bubble charts**: Interactive occupation mapping
- **Treemaps**: Hierarchical occupation visualization
- **Analysis dashboards**: Comprehensive multi-plot overviews

**Skills Gap Analysis:**
- **Skills histograms**: Distribution comparisons across skill categories
- **Radar plots**: Multi-dimensional skills profiling
- **Bubble charts**: Interactive skills mapping
- **Treemaps**: Hierarchical skills visualization
- **Common vs. unique skills analysis**: Identification of shared and distinctive competencies

All visualizations are automatically saved as files:
- **Interactive plots** (using Plotly): Saved as both HTML and PNG files
- **Static plots** (using Matplotlib/Seaborn): Saved as high-quality PNG files
- **Reports**: Saved as text files with detailed analysis summaries

The main scripts organize all outputs in structured directories with standardized naming conventions for easy identification and further processing. Visualizations can be easily customized for different sectors, company sizes, and analysis parameters.

This project provides a comprehensive framework for understanding skills and jobs gaps in the labor market, with powerful visualization tools and cutting-edge LLM classification capabilities.