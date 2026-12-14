# Hackathon 2 · TrailDesk and Idea 3

[Octopus assignment](https://octopus.developers.institute/courses/collection/253/course/1064/section/1786) · AI-Powered Document Search and Summarization System

The course offers three project ideas. TrailDesk implements document search for a retail support agent. The dataset sizes listed for content generation and sentiment analysis belong to the other ideas. The demonstration uses six fictional English handbooks with 24 passages.

| Step | Evidence in this project | How to check it |
| --- | --- | --- |
| 1. Scope and flow | [Architecture](ARCHITECTURE.md) describes extraction, indexing, search, summarization and source verification. | Start with the wet tent example and inspect the highlighted source. |
| 2. Upload and extraction | [Flask routes](app.py) and [parsers](engine.py) support selectable PDF text, DOCX and UTF-8 TXT via pypdf, python-docx and plain decoding. | Upload [Winter.txt](examples/Winter.txt). Tests also build PDF and Word inputs. |
| 3. Cleaning and chunks | The parser normalizes whitespace and removes repeated PDF margins. The target of up to 184 WordPiece tokens leaves room for metadata within MiniLM’s 256-token input. | Short sections stay intact. This is below the illustrative 200–500 range. |
| 4. Embeddings | [Models](models.py) runs all-MiniLM-L6-v2 locally with quantized ONNX Runtime and masked mean pooling. | Check the 384-dimensional normalized passage vectors in the indexing code. |
| 5. Vector storage | CPU FAISS IndexFlatIP with file, heading, passage number and PDF page metadata. | Open a match and inspect its citation. Removing an upload rebuilds the index. |
| 6. Query interface | The same encoder embeds queries. The app retrieves up to three passages in the selected scope and breaks near ties with word overlap. | Compare All documents and My uploads. |
| 7. Summarization | FLAN-T5-small reads the selected passages together with the question. Its draft helps choose up to two adjacent sentences from the first source. | Choose Top 3 for all three passages, or Auto to exclude distant matches. [Saved examples](evaluation/results.json) show draft and final extract separately. The displayed summary is extractive and cites one source. |
| 8. Evaluation | [Evaluation](EVALUATION.md) covers labeled passages and references, precision and recall at 1 and 3, BLEU, ROUGE-L and conditional perplexity. | Run evaluate.py, challenge.py and compare.py. Review errors as well as averages. |
| 9. CPU performance | Quantized models, embedding batches of four, and batch inference for multiple questions. Exact search keeps the small index simple. | compare.py exercises batches of two and four. The interactive path accepts one question at a time. |
| 10. Bonus automation | Each upload triggers an in-process queue with one indexing worker. The request waits until the new file is searchable. | Upload through Add document and search immediately. There is no filesystem watcher or durable message broker. The instructor decides bonus credit. |
| 11. Report and trade-offs | [Design choices](ARCHITECTURE.md) and [failure analysis](EVALUATION.md) explain limits, metrics and the proposed pilot. | Compare the raw boot-exchange draft with the actual policy and discuss unanswered questions. |

## Submission materials

- The [root README](README.md) covers the name, purpose, use case, features and setup on another computer, as requested in the [README chapter](https://octopus.developers.institute/courses/collection/253/course/1064/section/1786/chapter/3911).
- The [five-minute script](PITCH.md) accompanies the four slides and live demo. It covers the data, product decisions, business value, errors and proposed trial in the [mandatory pitch chapter](https://octopus.developers.institute/courses/collection/253/course/1064/section/1786/chapter/3939).
- Octopus asks students to contact the instructor for access to Hackathon2 assignments if needed. This checklist records implementation evidence. It does not certify enrollment, submission or grading.
