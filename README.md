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
[comment]: #TODO

## Authors
* **David Porochyn**
* **Imanuel Seidl**
* **Lorenz Leo Hermannstädter**
* **Serin Lee**