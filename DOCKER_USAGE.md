# Docker Usage Guide
## Organizational Skills Recommender

This guide provides comprehensive instructions for building and running the Organizational Skills Recommender using Docker.

## 🚀 Quick Start

### Lean Deployment Image

Use the deployment-specific files when you want the smallest API image.

```bash
docker build -f Dockerfile.deploy -t organizational-skills-recommender:deploy .

docker run --rm -p 8012:8012 \
  -e TRACKER_API_URL=https://skillab-tracker.csd.auth.gr/api \
  -e TRACKER_USERNAME=your_tracker_username \
  -e TRACKER_PASSWORD=your_tracker_password \
  organizational-skills-recommender:deploy
```

The deploy image uses:

- `requirements.deploy.txt` instead of the full `requirements.txt`
- Python 3.11 slim instead of Python 3.8
- a multi-stage build with a copied virtualenv
- only the API runtime files, not the notebook and visualization stack

### Prerequisites
- Docker (version 20.0+)
- Docker Compose (version 1.29+)
- At least 4GB RAM available for Docker
- Git (for cloning the repository)

### 1. Build the Docker Image

```bash
# Clone the repository (if not already done)
git clone <your-repo-url>
cd organizational_skills_recommender

# Build the Docker image
docker build -t organizational-skills-recommender .

# docker build -t your-image-name:tag .

# Or using docker-compose
docker-compose build
```

### 2. Quick Test Run

```bash
# Run the container and see available options
docker run --rm organizational-skills-recommender

# Interactive shell
docker run --rm -it organizational-skills-recommender /bin/bash
```

## 📋 Available Services

### 1. Interactive Development Environment

Start an interactive shell for development and testing:

```bash
# Using Docker
docker run --rm -it \
  -v $(pwd)/Data:/app/Data:ro \
  -v $(pwd)/outputs:/app/outputs:rw \
  organizational-skills-recommender /bin/bash

# Using Docker Compose
docker-compose up -d skills-recommender
docker-compose exec skills-recommender /bin/bash
```

### 2. Jupyter Notebook Server

Launch Jupyter Lab for interactive analysis:

```bash
# Using Docker Compose
docker-compose up jupyter

# Using Docker directly
docker run --rm -p 8888:8888 \
  -v $(pwd)/Data:/app/Data:ro \
  -v $(pwd)/outputs:/app/outputs:rw \
  -v $(pwd)/organizational_skills_recommender:/app/organizational_skills_recommender:rw \
  organizational-skills-recommender \
  jupyter lab --ip=0.0.0.0 --port=8888 --no-browser --allow-root --NotebookApp.token=''
```

Access Jupyter at: `http://localhost:8888`

### 3. Skills Gap Analysis

Run automated skills gap analysis:

```bash
# Using Docker Compose
docker-compose --profile analysis up skills-analysis

# Using Docker directly
docker run --rm \
  -v $(pwd)/Data:/app/Data:ro \
  -v $(pwd)/outputs:/app/outputs:rw \
  organizational-skills-recommender \
  python organizational_skills_recommender/main_skills_gap_analysis.py
```

### 4. Jobs Gap Analysis

Run automated jobs gap analysis:

```bash
# Using Docker Compose
docker-compose --profile analysis up jobs-analysis

# Using Docker directly
docker run --rm \
  -v $(pwd)/Data:/app/Data:ro \
  -v $(pwd)/outputs:/app/outputs:rw \
  organizational-skills-recommender \
  python organizational_skills_recommender/main_jobs_gap_analysis.py
```

### 5. LLM Inference

Run LLM-based classification and inference:

```bash
# Using Docker Compose (requires OpenAI API key)
OPENAI_API_KEY=your_key_here docker-compose --profile llm up llm-inference

# Using Docker directly
docker run --rm \
  -e OPENAI_API_KEY=your_key_here \
  -v $(pwd)/Data:/app/Data:ro \
  -v $(pwd)/outputs:/app/outputs:rw \
  organizational-skills-recommender \
  python organizational_skills_recommender/main_llm_inference.py
```

## 🔧 Configuration

### Environment Variables

Create a `.env` file in the project root:

```bash
# .env file
OPENAI_API_KEY=your_openai_api_key_here
BUILD_DATE=2024-01-01T00:00:00Z
VCS_REF=abc123
VERSION=1.0.0
```

### Volume Mounts

The Docker setup uses several volume mounts:

| Host Path | Container Path | Purpose | Access |
|-----------|----------------|---------|---------|
| `./Data` | `/app/Data` | Input data files | Read-only |
| `./outputs` | `/app/outputs` | Analysis outputs | Read-write |
| `./organizational_skills_recommender` | `/app/organizational_skills_recommender` | Source code (Jupyter) | Read-write |
| `./configs` | `/app/configs` | Custom configurations | Read-only |

### Custom Data Directory

If your data is in a different location:

```bash
# Mount custom data directory
docker run --rm \
  -v /path/to/your/data:/app/Data:ro \
  -v $(pwd)/outputs:/app/outputs:rw \
  organizational-skills-recommender \
  python organizational_skills_recommender/main_skills_gap_analysis.py
```

## 🎯 Common Use Cases

### 1. Running Complete Analysis Pipeline

```bash
# Create outputs directory
mkdir -p outputs

# Run skills analysis
docker-compose --profile analysis up skills-analysis

# Run jobs analysis
docker-compose --profile analysis up jobs-analysis

# View results
ls -la outputs/
```

### 2. Interactive Data Exploration

```bash
# Start Jupyter
docker-compose up -d jupyter

# Open browser to http://localhost:8888
# Navigate to /app/organizational_skills_recommender/ for notebooks
```

### 3. Custom Analysis Script

```bash
# Create custom script
cat > custom_analysis.py << 'EOF'
from main_skills_gap_analysis import MainSkillsGapAnalysis

# Custom analysis
analysis = MainSkillsGapAnalysis(
    output_dir="/app/outputs/custom_analysis",
    visualizations_to_create=['differences', 'unique']
)
analysis.run_complete_analysis()
EOF

# Run custom script
docker run --rm \
  -v $(pwd)/Data:/app/Data:ro \
  -v $(pwd)/outputs:/app/outputs:rw \
  -v $(pwd)/custom_analysis.py:/app/custom_analysis.py:ro \
  organizational-skills-recommender \
  python custom_analysis.py
```

### 4. GPU Support (for LLM inference)

```bash
# Build with CUDA support (modify Dockerfile)
# Uncomment GPU sections in docker-compose.yml

# Run with GPU
docker run --rm --gpus all \
  -e OPENAI_API_KEY=your_key_here \
  -v $(pwd)/Data:/app/Data:ro \
  -v $(pwd)/outputs:/app/outputs:rw \
  organizational-skills-recommender \
  python organizational_skills_recommender/main_llm_inference.py
```

## 🐛 Troubleshooting

### Common Issues

1. **Permission Denied on Outputs**
   ```bash
   # Fix permissions
   sudo chown -R $USER:$USER outputs/
   chmod -R 755 outputs/
   ```

2. **Memory Issues**
   ```bash
   # Increase Docker memory limit (Docker Desktop)
   # Or use memory limits
   docker run --memory=4g --memory-swap=8g ...
   ```

3. **Large Dataset Loading**
   ```bash
   # Use read-only mounts for large datasets
   -v /path/to/large/dataset:/app/Data:ro
   ```

4. **Port Already in Use (Jupyter)**
   ```bash
   # Use different port
   docker run -p 8889:8888 ... jupyter lab
   ```

### Debug Mode

```bash
# Run with debug output
docker run --rm -it \
  -v $(pwd)/Data:/app/Data:ro \
  -v $(pwd)/outputs:/app/outputs:rw \
  organizational-skills-recommender \
  python -u -m pdb organizational_skills_recommender/main_skills_gap_analysis.py
```

### Check Container Logs

```bash
# View logs
docker-compose logs skills-analysis
docker-compose logs jupyter

# Follow logs
docker-compose logs -f skills-analysis
```

## 🔒 Security Considerations

1. **Non-root User**: The container runs as a non-root user (`appuser`)
2. **Read-only Mounts**: Data directories are mounted read-only when possible
3. **API Keys**: Use environment variables or `.env` files for sensitive data
4. **Network Isolation**: Services run in isolated Docker networks

## 📊 Performance Optimization

### For Large Datasets

```bash
# Use tmpfs for temporary files
docker run --tmpfs /tmp:noexec,nosuid,size=2g ...

# Use specific CPU/memory limits
docker run --cpus="2.0" --memory="4g" ...
```

### For GPU Workloads

```bash
# Enable GPU support
docker run --gpus all ...

# Specific GPU
docker run --gpus device=0 ...
```

## 📝 Maintenance

### Cleanup

```bash
# Remove containers
docker-compose down

# Remove containers and volumes
docker-compose down --volumes

# Remove images
docker rmi organizational-skills-recommender

# Clean up Docker system
docker system prune -a
```

### Updates

```bash
# Rebuild with latest changes
docker-compose build --no-cache

# Pull latest dependencies
docker-compose pull
```

## 🤝 Support

For issues related to:
- **Docker setup**: Check this guide and Docker documentation
- **Application functionality**: Refer to the main README.md
- **Performance**: See performance optimization section above

## 📚 Additional Resources

- [Docker Documentation](https://docs.docker.com/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [NVIDIA Docker](https://github.com/NVIDIA/nvidia-docker) (for GPU support)
- [Project README](./README.md) (for application-specific details) 