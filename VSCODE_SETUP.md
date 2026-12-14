# Open OxyCare BD in VS Code — 5 minutes

## Option A (recommended): fresh copy on your PC
1. Download `oxycarebd-vscode.zip` (attached in chat).
2. Extract it to e.g. `D:\Projects\oxycarebd-vscode` (do **not** overwrite blindly if you have files in `D:\Projects\oxycarebd` — back that folder up first, or use the new folder name).
3. Install once: **Python 3.12** from python.org (tick "Add to PATH") and VS Code.
4. In VS Code: `File → Open Folder → D:\Projects\oxycarebd-vscode`. If it asks to install recommended extensions, click **Install** (Python extension is required).
5. Open the integrated terminal (`Ctrl+` `` ` ``) and run:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r backend\requirements.txt
   ```
6. Press **F5** (config "OxyCare BD: Run Server" is pre-built) → open http://127.0.0.1:8000/app
7. Admin login: `admin@oxycarebd.local` / `admin12345` (local dev only — change before real use).

## Option B: your existing folder
Copy the `.vscode/` folder from this zip into `D:\Projects\oxycarebd` and follow steps 4–7 above. The F5 / tasks configs will work there too.

## Works in VS Code without extra setup
- **F5** runs the server with debugger (`launch.json`)
- **Terminal → Run Task** → Install dependencies / Run server / Run tests (`tasks.json`)
- **Testing panel** discovers pytest (`settings.json`)
- Editor Testing / Python discovery uses `.venv`

## Notes
- `.venv/` and `oxycarebd.db` are intentionally NOT in the zip (created by steps above).
- No GitHub/domain/server connection happens in VS Code itself — see `CONNECTION_GUIDE.md`.
