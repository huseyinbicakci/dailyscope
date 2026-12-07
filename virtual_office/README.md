# Daily Scope Virtual Office

A separate Streamlit workspace inside the existing `dailyscope` repository.

## Run locally

```bash
cd virtual_office
python -m venv .venv
# Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
streamlit run app.py
```

## Deploy

Deploy `virtual_office/app.py` on Streamlit Community Cloud and set the app's main file path to `virtual_office/app.py`.

## Current scope

- Interactive Three.js 3D office floor with seven agent desks.
- Agent roster and approval-center shell.
- No Meta credentials or Instagram connection are required for this dashboard.
- Real research, product verification, image generation, approval persistence and publishing are not yet wired up.
- GitHub Actions can run scheduled Python jobs, but it is not a permanently running worker or a guarantee of continuous browsing.
- Instagram publishing without Meta's supported publishing interface is not enabled. The approval buttons remain disabled until a safe, supported publishing path is configured.
