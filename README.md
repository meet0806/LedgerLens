# LedgerLens | AI invoice review

A local, single-user prototype for accounts payable. It compares invoices with purchase orders and receipts, retrieves relevant operating procedures from Chroma, and drafts follow-up requests with a local LLM. A reviewer can edit the request and record a decision. The app cannot send messages or approve payments.

![LedgerLens sample batch](dashboard.png)

## Quick start

All vendors, invoices, purchase orders and policies in this repository are fictional. The demo runs locally with Python 3.12 and uses no paid API. To try the dashboard without downloading model weights, run these commands in PowerShell from the repository root.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:AP_EMBEDDINGS = "tfidf"
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8765
~~~

Open [the dashboard](http://127.0.0.1:8765) or [the FastAPI endpoints](http://127.0.0.1:8765/docs). This mode uses lexical vectors in Chroma and displays source policies when Ollama is unavailable. For semantic retrieval and generated drafts, follow the model setup below. Stop the server with Ctrl+C in its terminal.

## Demo walkthrough

1. Select **Alder Works**. The supplier billed 120 units at $45. Only 100 have been received. Compare the $900 difference to the receipt policy.
2. Click **Draft request**. Check the wording against the facts and the citation. Edit the text as needed. Edits are held in the page until refresh.
3. Select **Grove Tools** to see two policies. The invoice is $3,600. The supported amount is 35 received units × $85 agreed price, or $2,975. The $625 difference includes both issues without double counting.
4. Mark a case reviewed, filter the queue, and export the CSV for Excel. Reopen a case to undo a review. Only status changes persist, in a local SQLite event log. The flagged total always describes the original batch.

## Semantic retrieval and local LLM setup

After installing the Python packages above, start Ollama locally. Initial setup needs internet access and several GB of available disk space for the models.

~~~powershell
$env:AP_EMBEDDINGS = "semantic"
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('sentence-transformers/distiluse-base-multilingual-cased-v2', ignore_patterns=['onnx/*','openvino/*','*.h5','*.ot'])"
ollama pull qwen2.5vl:3b
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8765
~~~

If the embedding model is unavailable, set `$env:AP_EMBEDDINGS = "tfidf"` before starting. This uses lexical vectors with the same Chroma search. Set `$env:AP_MODEL` to change the local Ollama model. If Ollama cannot respond or a draft fails checks, the UI labels the original policy text **Policy fallback**. The sample data is fictional. Keep this unauthenticated app on localhost.

## How it works

| Stage | Implementation |
| --- | --- |
| Reconcile | `matching.py` reads the invoice and PO CSV files. Received quantities sit on the PO rows. All money is integer cents. Later duplicate submissions and unverified POs are flagged in full. |
| Retrieve | `retrieval.py` embeds six fictional procedures with a Sentence Transformer. Chroma stores the 512-dimensional vectors in memory. Cosine search selects the closest policy for each finding. |
| Draft | `workflow.py` uses LangChain Core runnables to connect retrieval, a prompt template, the Ollama chat endpoint, and structured Pydantic output. Only findings and retrieved policies enter the prompt. |
| Check | The app checks the citation list, screens numeric strings against findings and blocks several payment verbs. These checks cannot establish factual accuracy. The reviewer compares the request with source records before use. |
| Review | `app.py` serves a FastAPI dashboard, a CSV report and SQLite review history. The model has no write access to these actions. |

## Evaluate

Run with the same Python environment as the server. For a fresh virtual environment, replace `python` below with `.\.venv\Scripts\python.exe`.

~~~powershell
python -m pytest -q
python evaluate.py
python evaluate.py --live
~~~

The default evaluation checks the first policy returned for each finding against hand-labeled IDs. The live option also calls Ollama and prints the drafts, timings and fallback count. Read the wording before judging quality.

The fixture has 14 invoices totaling $42,505, with 6 invoices flagged for $8,375. Eight passed these rules. The seven findings use language close to the policy titles. A result of 7/7 on this small fixture measures the demo workflow only. No production savings, adoption or general accuracy have been established.

## Scope and handoff

- Synthetic single-line USD invoices, one order per nonduplicate invoice, exact positive price comparisons, and no taxes, shipping, credit memos or cumulative partial invoices. The first vendor and invoice-number pair in file order takes precedence.
- Policies in `data/policies.json` are fictional. Restart to rebuild the in-memory index. Review events are keyed by row ID, so use a separate database for a different batch.
- For support, check the terminal for model errors, run `ollama list`, verify the embedding cache and retry in lexical mode if needed. Preserve the review database when diagnosing an issue.
- Before piloting, validate matching tolerances, duplicate handling, process owners and policies with Finance. Include authentication, scoped access, secure data handling, record-level audit trails and representative evaluation cases. Test a larger set of paraphrased and out-of-scope questions. Compare against a simple lookup table for stable rules.
