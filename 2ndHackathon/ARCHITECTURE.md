# Why TrailDesk shows the original rule

An agent needs to know whether a return is eligible. A short answer is useful only if the agent can trace it to the policy. TrailDesk therefore separates finding a section from choosing the sentences to display.

## From upload to retrieval

Flask queues an upload and waits for indexing. The parser reads selectable PDF text with pypdf, Word paragraphs and table cells with python-docx, or plain UTF-8. It removes repeated PDF margins and keeps page numbers. The first line of a user upload is treated as text, because a line break can separate a word like “never” from the instruction that follows. Only the controlled demo format uses a first-line heading convention.

Short sections remain intact. Longer blocks split near sentence boundaries at up to 184 WordPiece tokens, leaving room for a title inside MiniLM’s 256-token input. Long unpunctuated runs split at words. Metadata records the filename, PDF page, passage number and heading or file stem.

The all-MiniLM-L6-v2 encoder runs through quantized ONNX Runtime on CPU in batches of four. Masked mean pooling and L2 normalization let FAISS IndexFlatIP use inner products as cosine similarity. Exact search suits a small collection. All results are ranked before applying the requested document filter and taking the first three. Deleting a file rebuilds the index from retained vectors.

## From retrieval to an extract

A best score below 0.38 produces no match. Matches from 0.38 to below 0.55 show a review warning and no copy action. These are demo heuristics. The score is a similarity measure, with no calibrated probability interpretation.

Within each score band, the first three candidates are reordered by cosine plus 0.05 times the fraction of distinct query words of five or more characters present in the heading or passage. Raw cosine controls the warning and abstention thresholds. This can put a slightly lower cosine first.

In Auto, FLAN-T5-small reads the concatenated passages scoring at least 0.38 and within 0.12 of the first match or higher. Fixed Top 1, 2 and 3 use the requested number of available matches once the first clears 0.38. The 512-token budget reserves up to 160 tokens for the question including EOS and divides the remainder among the passages. Long passages may be truncated. Greedy decoding stops at EOS or 56 tokens.

MiniLM scores each sentence with its heading against the query and the generated draft, weighting both equally. If the full normalized draft repeats part of the question absent from the first passage, the selector compares the query directly with sentences without headings. The best adjacent pair becomes the extract. A single sentence stays intact. Highlighting and copying refer to the same passage. Only the extract is returned as the summary through the search API.

This guards against invented wording. It can still choose an irrelevant rule or omit an exception. On a boot exchange question, the generator answered “Yes” while the policy explicitly excluded boots worn outside. Keeping the agent in control is the central design decision.

## Resource and product trade-offs

The app uses three CPU threads per inference session. Interactive search handles one question at a time. Library.answer_batch supports up to four queries and runs the FLAN encoder and decoder in batches with padding masks for the encoder. The evaluation script exercises batches of two and four. The simple decoder recomputes prior tokens and the server serializes index updates with searches. These choices trade throughput for predictable single-user behavior. The next useful test is a blinded comparison of agent decisions on anonymized tickets. Measure verified handling time and policy errors before claiming savings.
