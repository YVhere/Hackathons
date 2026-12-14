# TrailDesk

**Local policy search for outdoor retail support teams.** A customer asks whether they can exchange hiking boots after a weekend on the trail. The agent needs the exact exception in the returns policy before promising a replacement. TrailDesk searches the handbooks by meaning, highlights the relevant sentences and shows where they came from.

Developers Institute Hackathon #2, Idea 3. This is a single-user English-language demonstration with six fictional handbooks. It needs a CPU and no API key.

![An orange tent on a mountain lake, from the TrailDesk interface](static/alpine.svg)

## Run on another computer

Use Python **3.12** with a 64-bit system. The release was tested on macOS with Apple Silicon. First setup needs internet for packages and approximately 115 MiB of pinned model files. Allow about 500 MB of free disk space plus installation caches. No cloud calls are needed for search.

On a Mac with uv or Python 3.12, run `zsh Start.command` from this folder. It sets up a project environment, verifies the models and opens the browser. Keep Terminal open while using the demo. If macOS prevents opening the launcher, use the manual commands below.

### Manual setup on macOS or Linux

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python models.py
python app.py
```

### Manual setup on Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe models.py
.\.venv\Scripts\python.exe app.py
```

Open [TrailDesk on localhost](http://127.0.0.1:8765/). Use Ctrl+C in Terminal to stop the server. On later runs activate the same environment and run `python app.py`. If a download was interrupted, run `python models.py` again. It verifies existing files by SHA-256 before downloading missing or damaged ones. If port 8765 is busy, first check whether the app is already running.

## Try it

1. The opening question about a wet tent should show the drying instruction and the original return policy. Select another matching passage to inspect it. The summary stays linked to source 1.
2. Choose **Boot exchange**. The exception for outdoor wear rules out a size exchange. **Copy** includes a citation. Check the passage before replying.
3. Ask “How much does a new tent cost?” The demo corpus has no prices for new tents. Only a weakly related passage appears, with a warning and no copy button. “What is the WiFi password?” should return no match.
4. Choose **Add document** and upload [Winter.txt](examples/Winter.txt). Ask “When do snowshoe rentals start?” The result should say January 15. **Library** lets you remove the file. Choose **My uploads** in the search filter to exclude the demo documents.
5. Change **Context** to **Top 3** to send all three matches to the generator. **Auto** leaves out weaker passages. The result always cites the first source.
6. **Evaluation** shows saved benchmark results for the demo corpus. See the [five-minute pitch](PITCH.md) for a timed walkthrough.

On 48 new synthetic questions, the revised app included the requested phrase in 42 extracts, up from 39. Two of 12 questions without an answer still produced a match without a weak-match warning. Keep a human reviewer in the loop. See the [assignment checklist](ASSIGNMENT.md).

## How it works

Flask receives PDF, Word DOCX or UTF-8 TXT uploads. A single-worker indexing queue processes each file automatically. The request waits for a completed update. A lock keeps searches consistent during changes. MiniLM generates normalized 384-dimensional passage vectors. FAISS retrieves up to three matches. FLAN-T5 generates an internal draft from the strongest passages. The final extract quotes up to two adjacent sentences from the highest-ranked source. See [architecture and trade-offs](ARCHITECTURE.md).

The app runs on the loopback interface. Uploaded documents are shared across tabs connected to that process. Removing a file updates the index. Stopping the process clears uploads. The application stores no persistent upload collection or query history. Flask may use temporary storage when receiving files. **All documents** combines fictional and uploaded material. Use the scope selector for a specific file.

## Reproduce the checks

With the same environment active and the models installed, run the following from the project root. The Mac launcher environment uses `.local/venv/bin/python`.

```sh
python -m unittest -v
python evaluate.py
python challenge.py
python compare.py
```

The first command runs 26 tests, including a concurrent upload/search/removal test. The malformed PDF test intentionally triggers a parser warning. The three scripts replace the corresponding JSON reports in [evaluation](evaluation). They use only the fictional handbooks. Reload the web page to see the new results. See [test design and measured results](EVALUATION.md).

## Limits

- English text only. Scans need OCR first. Complex PDF columns, tables, headers and cross-page exceptions can lose context. A high similarity score does not prove the policy answers the question.
- At most 5 MiB, 60 PDF pages, 150,000 extracted characters and 400 passages per upload. DOCX expanded size is limited to 25 MiB. The in-memory collection holds 1,200 passages including demo files.
- Use trusted files on your own machine. This Flask development server has no accounts, production isolation, malware scanning or access control for multiple users. The app never sends customer replies.
- The source archive excludes virtual environments, model weights and uploads. Model downloads use the pinned [MiniLM conversion](https://huggingface.co/Xenova/all-MiniLM-L6-v2) and [FLAN-T5 conversion](https://huggingface.co/Xenova/flan-t5-small). See [models.py](models.py) for revisions and checksums.
