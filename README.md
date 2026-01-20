# RCS LLM 1

## Description

This project is designed to assist safety engineers in the Hazard Analysis and Risk Assessment (HARA) process. It generates a solid starting point for each hazard analysis step using Large Language Models (LLMs), allowing safety engineers to focus on expert refinement rather than drafting from scratch.

## Visuals
[comment]: #TODO

## Features

* **Automated Baseline Generation:** Generates initial drafts for every step of the HARA process, eliminating the "blank page" problem.

* **Feedback-Driven Refinement:** Includes an "Improve" feature for every step. Simply type your feedback and the AI will regenerate the result to match your intent.

* **Manual Control:** In addition to AI regeneration, you can manually edit any part of the output to ensure the wording meets precise safety standards.

* **Hazard Traceability:** The tool maintains a strict link between steps by following the hazards. You can trace every hazard through the whole process, ensuring nothing is lost.

* **Step-by-Step Guidance:** A structured workflow that leads you through the entire analysis, ensuring consistency across all generated outputs.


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

1. Make sure you have at least python 3.12 installed.

2. Clone the repository:
    ```bash
    git clone https://gitlab.lrz.de/00000000014B87F3/rcs-llm-1.git
    ```

3. Run the setup.sh script: 
   ```bash
   ./setup.sh
   ```
   This creates a virtual python environment and installs the required packages. 


4. Activate the virtual environment:
    ```bash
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
* **David Porochyn**
* **Imanuel Seidl**
* **Lorenz Leo Hermannstädter**
* **Serin Lee**