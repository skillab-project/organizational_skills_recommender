# Organizational Skills Recommender Dockerfile
# Multi-stage build for production-ready container

# =============================================================================
# Stage 1: Base dependencies and system packages
# =============================================================================
FROM python:3.9-slim as base

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DEBIAN_FRONTEND=noninteractive

# Install system dependencies
RUN apt-get update && apt-get install -y \
    # Core system utilities
    curl \
    wget \
    git \
    # OpenCV dependencies
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    libglib2.0-0 \
    libgtk-3-0 \
    # Image processing libraries
    libgl1-mesa-glx \
    libglib2.0-0 \
    # Additional dependencies for matplotlib and plotting
    libfreetype6-dev \
    libpng-dev \
    libjpeg-dev \
    # Build tools (needed for some Python packages)
    build-essential \
    gcc \
    g++ \
    # Clean up
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# =============================================================================
# Stage 2: Python dependencies
# =============================================================================
FROM base as python-deps

# Upgrade pip and install wheel
RUN pip install --upgrade pip setuptools wheel

# Copy requirements first (for better Docker layer caching)
COPY requirements.txt /tmp/requirements.txt

# Install Python dependencies
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# Install additional packages that might be needed for visualization rendering
RUN pip install --no-cache-dir \
    kaleido \
    nbconvert \
    jupyterlab

# =============================================================================
# Stage 3: Application setup
# =============================================================================
FROM python-deps as app

# Create non-root user for security
RUN groupadd -r appuser && useradd -r -g appuser appuser

# Set working directory
WORKDIR /app

# Create necessary directories with proper permissions
RUN mkdir -p /app/src /app/Data /app/visualizations_all /app/visualizations_jobs_all \
             /app/visualizations_jobs_selected /app/visualizations_selected /app/outputs \
    && chown -R appuser:appuser /app

# Copy application code
COPY --chown=appuser:appuser src/ /app/src/
COPY --chown=appuser:appuser Data/ /app/Data/
COPY --chown=appuser:appuser *.md /app/
COPY --chown=appuser:appuser requirements.txt /app/

# Copy existing visualization directories if they exist
COPY --chown=appuser:appuser visualizations_all/ /app/visualizations_all/ 2>/dev/null || true
COPY --chown=appuser:appuser visualizations_jobs_all/ /app/visualizations_jobs_all/ 2>/dev/null || true
COPY --chown=appuser:appuser visualizations_jobs_selected/ /app/visualizations_jobs_selected/ 2>/dev/null || true
COPY --chown=appuser:appuser visualizations_selected/ /app/visualizations_selected/ 2>/dev/null || true

# Switch to non-root user
USER appuser

# Set Python path
ENV PYTHONPATH="/app/src:${PYTHONPATH}"

# Configure matplotlib to use non-interactive backend
ENV MPLBACKEND=Agg

# =============================================================================
# Runtime configuration
# =============================================================================

# Expose port for Jupyter notebooks (if needed)
EXPOSE 8888

# Create volume mount points for external data and outputs
VOLUME ["/app/Data", "/app/outputs"]

# Health check
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD python -c "import sys; sys.exit(0)" || exit 1

# Default command options
# Users can override this when running the container
CMD ["python", "-c", "\
print('🚀 Organizational Skills Recommender Container Started!'); \
print('📍 Working directory: /app'); \
print('📁 Available scripts in /app/src/:'); \
import os; \
[print(f'   - {f}') for f in sorted(os.listdir('/app/src')) if f.endswith('.py')]; \
print(''); \
print('🔧 Usage Examples:'); \
print('   # Run skills gap analysis:'); \
print('   docker run --rm -v $(pwd)/outputs:/app/outputs your-image python src/main_skills_gap_analysis.py'); \
print(''); \
print('   # Run jobs gap analysis:'); \
print('   docker run --rm -v $(pwd)/outputs:/app/outputs your-image python src/main_jobs_gap_analysis.py'); \
print(''); \
print('   # Start Jupyter notebook server:'); \
print('   docker run --rm -p 8888:8888 -v $(pwd)/outputs:/app/outputs your-image jupyter lab --ip=0.0.0.0 --port=8888 --no-browser --allow-root'); \
print(''); \
print('   # Interactive shell:'); \
print('   docker run --rm -it -v $(pwd)/outputs:/app/outputs your-image /bin/bash'); \
print(''); \
print('📊 Available analysis types:'); \
print('   - Skills gap analysis'); \
print('   - Jobs gap analysis'); \
print('   - LLM inference'); \
print('   - Visualization generation'); \
print(''); \
print('💡 Mount your data directory:'); \
print('   -v $(pwd)/your-data:/app/Data'); \
print(''); \
"]

# =============================================================================
# Build arguments and metadata
# =============================================================================

# Build arguments for customization
ARG BUILD_DATE
ARG VCS_REF
ARG VERSION

# Metadata
LABEL org.label-schema.schema-version="1.0" \
      org.label-schema.build-date=$BUILD_DATE \
      org.label-schema.name="organizational-skills-recommender" \
      org.label-schema.description="A comprehensive framework for analyzing skills and jobs gaps using ML and LLM techniques" \
      org.label-schema.version=$VERSION \
      org.label-schema.vcs-ref=$VCS_REF \
      org.label-schema.vendor="SKILLAB" \
      maintainer="Your Organization"

# =============================================================================
# Additional Notes:
# =============================================================================
# 
# GPU Support:
# To enable GPU support for PyTorch, build with CUDA base image:
# FROM nvidia/cuda:11.8-devel-ubuntu20.04 as base
# Then install python3.9 and continue with the same steps
#
# Memory Optimization:
# For large datasets, consider adding memory limits:
# --memory=4g --memory-swap=8g
#
# Custom Data:
# Mount your data directory: -v /path/to/your/data:/app/Data
#
# Outputs:
# Mount outputs directory: -v /path/to/outputs:/app/outputs
# ============================================================================= 