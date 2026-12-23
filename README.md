# AI Recipe Planner — Flask + Ollama Gemma 4

A beginner-friendly mini project that suggests recipes from ingredients you already have. It uses your local Ollama model; no cloud API key or database is required.

## Requirements

- Windows 10/11
- Python 3.10 or newer
- Ollama installed and running
- The model `gemma4:latest` downloaded in Ollama

## 1. Check your Ollama model

Open Command Prompt:

```bash
ollama list
```

If `gemma4:latest` is not listed, pull it:

```bash
ollama pull gemma4:latest
```

Start Ollama if it is not already running:

```bash
ollama serve
```

Keep Ollama running while using the application. In a normal Windows installation, Ollama may already run in the background.

## 2. Open the project folder

Extract `AI_Recipe_Planner.zip`. Open Command Prompt in the extracted `AI_Recipe_Planner` folder.

## 3. Create a virtual environment (recommended)

```bash
python -m venv venv
venv\Scripts\activate
```

## 4. Install dependencies

```bash
pip install -r requirements.txt
```

## 5. Run the application

```bash
python app.py
```

Open this address in your browser:

http://127.0.0.1:5000

## How to use

1. Enter ingredients separated by commas.
2. Choose a meal type, cuisine and dietary preference.
3. Select the number of servings.
4. Click **Generate my recipe**.
5. Gemma 4 generates a recipe with instructions and optional/missing ingredients.

## Configuration

By default, the app calls Ollama at `http://localhost:11434` and uses `gemma4:latest`.

To use another Ollama model, set the environment variable before running Flask:

```bash
set OLLAMA_MODEL=gemma4:latest
python app.py
```

To change the Ollama server URL:

```bash
set OLLAMA_URL=http://localhost:11434
python app.py
```

## Troubleshooting

- **Cannot connect to Ollama:** Start Ollama. Check `http://localhost:11434` is reachable.
- **Model not found:** Run `ollama list`, then `ollama pull gemma4:latest` if needed.
- **Slow response:** Local language models can take time, especially on computers with limited RAM. Wait for the request to finish.
- **Port 5000 is busy:** Close the other application using port 5000, or change the port in the final `app.run(...)` line in `app.py`.

## Project structure

```text
AI_Recipe_Planner/
├── app.py
├── requirements.txt
├── README.md
├── templates/
│   ├── index.html
│   └── result.html
└── static/
    └── css/
        └── style.css
```

## Mini-project note

This is a demonstration application. Recipe suggestions are AI-generated and may need checking for ingredient quantities, allergies and food safety before cooking.
