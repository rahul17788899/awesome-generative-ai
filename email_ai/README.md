# Email Content Generator (AI)

A tiny CLI to generate email subject lines and bodies. Works offline with templated heuristics and optionally uses OpenAI if `OPENAI_API_KEY` is set.

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r email_ai/requirements.txt
```

## Usage

```bash
python email_ai/generate_email.py --purpose "Onboarding welcome" --audience "new users" --tone "friendly" --cta "Start your first project"
```

- To enable OpenAI, export an API key:

```bash
export OPENAI_API_KEY=sk-... # or set in .env
```

- With a file brief:

```bash
python email_ai/generate_email.py --brief-file brief.txt
```

## Output

The CLI prints JSON with `subject` and `body_html` fields.