# RCS LLM 1

## Description
This project is a tool to guide you through the entire HARA (Hazard Analysis and Risk Assessment) process. For each step it generates a baseline on which you can then iterate.

## Prerequisites
- Python 3.12 or higher
- Redis Stack (with RedisJSON module)

## Installation

### 1. Install Redis Stack

**macOS (Homebrew):**
```bash
brew tap redis-stack/redis-stack
brew install redis-stack-server
```

**Linux:**
```bash
curl -fsSL https://packages.redis.io/gpg | sudo gpg --dearmor -o /usr/share/keyrings/redis-archive-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/redis-archive-keyring.gpg] https://packages.redis.io/deb $(lsb_release -cs) main" | sudo tee /etc/apt/sources.list.d/redis.list
sudo apt-get update
sudo apt-get install redis-stack-server
```

### 2. Install Python Dependencies

Run the setup script which creates a virtual environment and installs required packages:
```bash
./setup.sh
source .venv/bin/activate
```

## Usage

### 1. Start Redis Stack
```bash
redis-stack-server
```

### 2. Start the UI
In a separate terminal (with the virtual environment activated):
```bash
streamlit run ui.py
```

The app will be available at http://localhost:8501

### Pipeline Steps
1. **System & Persons** - Define your system and identify persons at risk
2. **Hazards** - Generate and refine hazard identification
3. **Safety Rating** - Determine safety ratings (ASIL, SIL, DAL, PL, etc.)
4. **Physical Impacts** - Map hazards to physical values causing harm
5. **Failure Modes** - Identify actuator failure modes
6. **Safety Goals** - Generate safety goals from hazards
7. **Safety Requirements** - Generate safety requirements
8. **Results** - View complete HARA summary

Each step allows you to generate a baseline using AI, then refine it with feedback.

## Authors
David Porochyn, Lorenz Leo Hermannstädter, Serin Lee, Imanuel Seidl
