import os
import time
import subprocess
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_file
import pandas as pd

# ======== Whisper import =========
try:
    import whisper
except Exception as e:
    print("Whisper import failed:", e)
    print("Run: pip install -U openai-whisper")
    raise

# ======== App init =========
app = Flask(__name__, static_folder="static", template_folder="templates")

# ======== Model Load =========
MODEL_NAME = os.environ.get("WHISPER_MODEL", "tiny")
print(f"\n[INFO] Loading Whisper model: {MODEL_NAME} ...")
model = whisper.load_model(MODEL_NAME)
print("[INFO] Whisper model loaded successfully.\n")

RESULTS_FILE = "results.csv"
CSV_COLUMNS = [
    "Participant", "Age Group", "Language", "Command Type",
    "Latency (ms)", "Recognized Text", "Timestamp", "Consent"
]

# ======== Create results file if missing =========
if not os.path.exists(RESULTS_FILE):
    df = pd.DataFrame(columns=CSV_COLUMNS)
    df.to_csv(RESULTS_FILE, index=False)
    print("[INFO] Created empty results.csv")

# ======== Helper: Convert .webm → .wav using FFmpeg =========
def convert_to_wav(input_path, output_path):
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-i", input_path, "-ar", "16000", "-ac", "1", output_path],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
        )
        return True
    except Exception as e:
        print("[ERROR] ffmpeg conversion failed:", e)
        return False

# ======== Routes =========
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/upload", methods=["POST"])
def upload_audio():
    name = request.form.get("name", "Anonymous").strip()
    age_group = request.form.get("age", "")
    language = request.form.get("language", "en")
    command_type = request.form.get("command_type", "Custom")
    consent = request.form.get("consent", "no")

    if "audio_data" not in request.files:
        return jsonify({"error": "No audio file received."}), 400

    f = request.files["audio_data"]
    incoming = f.filename or "upload"

    temp_dir = "temp"
    os.makedirs(temp_dir, exist_ok=True)
    in_path = os.path.join(temp_dir, f"{int(time.time() * 1000)}_{incoming}")
    f.save(in_path)

    wav_path = in_path + ".wav"
    ok = convert_to_wav(in_path, wav_path)
    if not ok:
        if os.path.exists(in_path):
            os.remove(in_path)
        return jsonify({"error": "Audio conversion failed. Ensure FFmpeg is installed."}), 500

    # ======== Run Whisper transcription + latency measurement ========
    start = time.time()
    try:
        print(f"\n[DEBUG] Transcribing: {wav_path} | Language={language}")
        # Force correct language (en or ur only)
        if language not in ["en", "ur"]:
            language = None

        result = model.transcribe(wav_path, language=language)
        print("[DEBUG] Raw Whisper Output:", result)

        text = result.get("text", "").strip()
        if not text:
            text = "[No speech detected or unclear audio]"
    except Exception as e:
        print("[ERROR] Whisper transcription failed:", e)
        text = "[Transcription error]"
    end = time.time()

    latency_ms = round((end - start) * 1000, 2)
    print(f"[DEBUG] Latency: {latency_ms} ms | Recognized Text: {text}\n")

    # ======== Save results ========
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    new_row = {
        "Participant": name,
        "Age Group": age_group,
        "Language": language,
        "Command Type": command_type,
        "Latency (ms)": latency_ms,
        "Recognized Text": text,
        "Timestamp": timestamp,
        "Consent": "yes" if consent == "yes" else "no"
    }

    try:
        df = pd.read_csv(RESULTS_FILE)
        df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
        df.to_csv(RESULTS_FILE, index=False)
    except Exception as e:
        print("[ERROR] Failed to write CSV:", e)

    # ======== Cleanup ========
    try:
        if os.path.exists(in_path):
            os.remove(in_path)
        if os.path.exists(wav_path):
            os.remove(wav_path)
    except Exception:
        pass

    return jsonify({"text": text, "latency": latency_ms, "timestamp": timestamp})

@app.route("/results")
def show_results():
    try:
        df = pd.read_csv(RESULTS_FILE)
        # Sort by Timestamp (latest first)
        if "Timestamp" in df.columns:
            df["Timestamp"] = pd.to_datetime(df["Timestamp"], errors="coerce")
            df = df.sort_values(by="Timestamp", ascending=False)
        else:
            df = df.sort_index(ascending=False)
    except Exception as e:
        print("[ERROR] Could not read or sort CSV:", e)
        df = pd.DataFrame(columns=CSV_COLUMNS)

    # Generate HTML table with delete buttons
    html_rows = ""
    for idx, row in df.iterrows():
        html_rows += f"""
        <tr>
          <td>{idx}</td>
          <td>{row.get('Participant','')}</td>
          <td>{row.get('Age Group','')}</td>
          <td>{row.get('Language','')}</td>
          <td>{row.get('Command Type','')}</td>
          <td>{row.get('Model Used','')}</td>
          <td>{row.get('Latency (ms)','')}</td>
          <td>{row.get('Recognized Text','')}</td>
          <td>{row.get('Timestamp','')}</td>
          <td>{row.get('Consent','')}</td>
          <td><button onclick="deleteRow({idx})">🗑️</button></td>
        </tr>
        """

    return f"""
    <html>
      <head>
        <title>Results</title>
        <link rel="stylesheet" href="/static/style.css">
        <style>
          table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
          }}
          th, td {{
            border: 1px solid #30363d;
            padding: 8px;
            text-align: center;
          }}
          th {{
            background-color: #161b22;
            color: #00d1b2;
          }}
          tr:nth-child(even) {{ background-color: #1c222b; }}
          button {{
            background: #ff5555;
            color: white;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            padding: 4px 8px;
          }}
          button:hover {{ opacity: 0.85; }}
        </style>
      </head>
      <body style="padding:20px; background:#0e1117; color:#fff;">
        <h2>Collected Results</h2>
        <p><a href="/">← Back to app</a> | <a href="/download">Download CSV</a> | <button onclick="deleteAll()">Delete All</button></p>
        <table>
          <tr>
            <th>ID</th><th>Participant</th><th>Age Group</th><th>Language</th>
            <th>Command</th><th>Model</th><th>Latency (ms)</th>
            <th>Recognized Text</th><th>Timestamp</th><th>Consent</th><th>Action</th>
          </tr>
          {html_rows if html_rows else '<tr><td colspan="11">No data available</td></tr>'}
        </table>

        <script>
          async function deleteRow(index) {{
            if (!confirm('Delete this entry?')) return;
            const res = await fetch('/delete?index=' + index, {{ method: 'POST' }});
            if (res.ok) location.reload();
            else alert('Failed to delete row.');
          }}

          async function deleteAll() {{
            if (!confirm('⚠️ Delete ALL entries? This cannot be undone.')) return;
            const res = await fetch('/delete?all=true', {{ method: 'POST' }});
            if (res.ok) location.reload();
            else alert('Failed to delete all rows.');
          }}
        </script>
      </body>
    </html>
    """


@app.route("/delete", methods=["POST"])
def delete_entry():
    index = request.args.get("index")
    delete_all = request.args.get("all")

    try:
        df = pd.read_csv(RESULTS_FILE)
    except Exception:
        return jsonify({"error": "Could not read CSV"}), 500

    if delete_all:
        # Confirmed delete all
        df = pd.DataFrame(columns=CSV_COLUMNS)
        df.to_csv(RESULTS_FILE, index=False)
        print("[INFO] All entries deleted.")
        return jsonify({"status": "all_deleted"}), 200

    if index is not None:
        try:
            index = int(index)
            df.drop(index, inplace=True)
            df.reset_index(drop=True, inplace=True)
            df.to_csv(RESULTS_FILE, index=False)
            print(f"[INFO] Deleted row {index}.")
            return jsonify({"status": "deleted"}), 200
        except Exception as e:
            print("[ERROR] Deletion failed:", e)
            return jsonify({"error": "Deletion failed"}), 500

    return jsonify({"error": "No index provided"}), 400


@app.route("/download")
def download_csv():
    return send_file(RESULTS_FILE, as_attachment=True)

# ======== Run app =========
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
