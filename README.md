# RCS LLM 1

LLM-assisted Hazard Analysis and Risk Assessment (HARA) for safety engineers.

## Description

This project is designed to assist safety engineers in the Hazard Analysis and Risk Assessment (HARA) process. HARA is the step in functional safety standards such as ISO 26262 and IEC 61508 where the hazards of a system are identified, rated and turned into safety goals and requirements.

The tool generates a solid starting point for each HARA step using Large Language Models (LLMs), allowing safety engineers to focus on expert refinement rather than drafting from scratch.

It was developed as a team project at the Technical University of Munich (TUM).

## Visuals

![HARA pipeline](report/figures/pipeline.drawio.svg)

## Features

* **Automated Baseline Generation:** Generates initial drafts for every step of the HARA process, eliminating the "blank page" problem.

* **Feedback-Driven Refinement:** Includes an "Improve" feature for every step. Simply type your feedback and the AI will regenerate the result to match your intent.

* **Manual Control:** In addition to AI regeneration, you can manually edit any part of the output to ensure the wording meets precise safety standards.

* **Hazard Traceability:** The tool maintains a strict link between steps by following the hazards. You can trace every hazard through the whole process in the Hazard Inspector, ensuring nothing is lost.

* **Multi-Domain Safety Ratings:** Rates hazards according to the standard of your domain (automotive ASIL, industrial SIL, aerospace DAL, machinery PL, medical, military), or auto-detects the domain from the system description.

* **Step-by-Step Guidance:** A structured workflow that leads you through the entire analysis, ensuring consistency across all generated outputs.

* **Text or UML Input:** Describe your system in plain English or provide a UML diagram (XMI/JSON).

* **JSON Import/Export:** Import results for any step from JSON, and export the whole analysis to JSON files.

## Installation

### 1. Install Graphviz

Graphviz is used to draw the hazard graphs in the Hazard Inspector.

#### macOS
**Using Homebrew (recommended)**
```bash
brew install graphviz
```

#### Linux
**Available on most package managers**, for example:
```bash
sudo apt install graphviz   # Debian/Ubuntu
sudo dnf install graphviz   # Fedora
```

### 2. Make sure you have Python 3.12 or newer installed.

### 3. Clone the repository:
```bash
git clone https://github.com/DavidPorochyn/LLM-assisted-HARA.git
cd LLM-assisted-HARA
```

### 4. Run the setup.sh script:
```bash
./setup.sh
```
This creates a virtual python environment and installs the required packages.

### 5. Activate the virtual environment:
```bash
source .venv/bin/activate
```

### 6. Add your API key:
Create a `.env` file in the project root with your OpenAI API key:
```bash
echo "OPENAI_API_KEY=your-key-here" > .env
```
The `.env` file is ignored by git, so your key is never committed.

## Usage

### Start the UI
With the virtual environment activated:
```bash
streamlit run ui.py
```

The app will be available at http://localhost:8501

Results are stored in an in-memory database, so they are lost when the app restarts. Use **Export All** in the sidebar to save them as JSON files in `outputs/`.

### Pipeline Steps
1. **System & Persons** - Define your system and identify persons at risk
2. **Hazards** - Generate and refine hazard identification
3. **Safety Rating** - Determine safety ratings (ASIL, SIL, DAL, PL, etc.)
4. **Physical Impacts** - Map hazards to physical values causing harm
5. **Failure Modes** - Identify actuator failure modes
6. **Safety Goals** - Generate safety goals from hazards
7. **Safety Requirements** - Generate safety requirements
8. **Results** - View complete HARA summary
9. **Hazard Inspector** - Trace a single hazard through every step as a graph

Each step allows you to generate a baseline using AI, then refine it with feedback.

### Choosing a Model
The default model is `openai:gpt-5-mini`, set by `DEFAULT_MODEL` in `ui.py`. Models are called through [aisuite](https://github.com/andrewyng/aisuite), so other providers (e.g. `anthropic:...`) can be used by changing this value and adding the provider's API key (e.g. `ANTHROPIC_API_KEY`) to `.env`. An OpenAI key is still required, because the safety requirements step uses OpenAI embeddings.

### Running the Tests
```bash
pytest
```
The unit tests cover the database layer and need no API key. The `src/tests/*_testing.py` files are manual experiment scripts that call the LLM APIs.

## Authors
* **David Porochyn**
* **Imanuel Seidl**
* **Lorenz Leo Hermannstädter**
* **Serin Lee**
