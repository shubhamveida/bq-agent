# BigQuery AI Agent

This project uses Streamlit and Google Cloud libraries to build an AI-powered BigQuery app.

## Prerequisites

- Python `3.11` or newer
- `pip` available

## Setup a Python 3.11+ Virtual Environment

1. Open a terminal in this project folder.
2. Verify your Python version:

```bash
python3 --version
```

You should see `3.11.x` or higher.

### macOS / Linux

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Windows (PowerShell)

Create and activate a virtual environment:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
```

If script execution is blocked, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

## Install Dependencies

With the virtual environment activated:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

## Run the Streamlit App

```bash
streamlit run app.py
```

## Deactivate Virtual Environment

When you are done:

```bash
deactivate
```
