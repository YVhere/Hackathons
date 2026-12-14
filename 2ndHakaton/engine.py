"""Document parsing, local vector search and evidence-aligned summaries."""

import re
import zipfile
from collections import Counter
from io import BytesIO
from pathlib import Path
from time import perf_counter

import faiss
import numpy as np
from docx import Document
from pypdf import PdfReader

DEMO = Path(__file__).parent / "data" / "demo"
LIMIT = 5 * 1024 * 1024
THRESHOLD = 0.38
REVIEW_THRESHOLD = 0.55
faiss.omp_set_num_threads(1)


def extract(name, data):
    if not data or len(data) > LIMIT:
        raise ValueError("Choose a nonempty document under 5 MB.")
    suffix = Path(name).suffix.lower()
    if suffix not in (".pdf", ".txt", ".docx"):
        raise ValueError("Choose a PDF, DOCX or UTF-8 TXT file.")
    try:
        if suffix == ".pdf":
            pdf = PdfReader(BytesIO(data))
            if pdf.is_encrypted or len(pdf.pages) > 60:
                raise ValueError()
            pages = [page.extract_text() or "" for page in pdf.pages]
        elif suffix == ".docx":
            with zipfile.ZipFile(BytesIO(data)) as archive:
                if sum(item.file_size for item in archive.infolist()) > 25 * 1024**2:
                    raise ValueError()
            doc = Document(BytesIO(data))
            # Keep Word headings with their policy paragraphs. Avoid heading-only hits.
            lines = []
            section = ""
            for p in doc.paragraphs:
                text = " ".join(p.text.split())
                if not text:
                    continue
                style = (p.style.name if p.style else "").lower()
                if style.startswith("heading") or style == "title":
                    section = text
                else:
                    lines.append(f"{section}: {text}" if section else text)
            if section and not lines:
                lines.append(section)
            lines += [
                " | ".join(c.text for c in r.cells) for t in doc.tables for r in t.rows
            ]
            pages = ["\n\n".join(lines)]
        else:
            pages = [data.decode("utf-8-sig").replace("\r\n", "\n")]
            if "\x00" in pages[0]:
                raise ValueError()
    except Exception as exc:
        raise ValueError(
            "Cannot read this file. Use UTF-8 text, a valid DOCX or an unlocked PDF up to 60 pages."
        ) from exc
    if sum(map(len, pages)) > 150000:
        raise ValueError("This demo accepts up to 150,000 characters per file.")
    # Only remove recurring margins on multi-page documents.
    rows = [[line.strip() for line in page.strip().splitlines()] for page in pages]
    margins = Counter(
        line for row in rows if len(row) > 2 for line in {row[0], row[-1]}
    )
    for row in rows:
        if len(row) > 2:
            for i in (0, -1):
                if margins[row[i]] >= max(3, len(rows) * 0.6):
                    row[i] = ""
    return ["\n".join(row) for row in rows]


def split_sentences(text):
    return re.split(r"(?<=[.!?])\s+", text.strip())


def chunks(model, name, data, demo=False):
    result = []
    for page, raw in enumerate(extract(name, data), 1):
        for block in re.split(r"\n\s*\n", raw):
            lines = block.strip().splitlines()
            if not lines:
                continue
            title = Path(name).stem
            if (
                demo
                and len(lines) > 1
                and len(lines[0]) <= 65
                and not re.search(r"[.!?]$", lines[0])
            ):
                title = lines.pop(0)
            body = " ".join(" ".join(lines).split())
            if not body:
                continue
            # Keep short policy sections intact. Bound longer ones by WordPiece count.
            pending = []
            size = 0
            for sentence in split_sentences(body):
                encoded = model.bert.encode(sentence, add_special_tokens=False)
                # Preserve complete sentences up to 184 tokens, even near a block boundary.
                offsets = encoded.offsets + [
                    pair for part in encoded.overflowing for pair in part.offsets
                ]
                if not offsets:
                    continue
                if pending and (size + len(offsets) > 184 or size >= 140):
                    result.append(
                        {"title": title, "page": page, "text": " ".join(pending)}
                    )
                    pending, size = [], 0
                # Unusually long unpunctuated runs can still be split between words.
                if len(offsets) > 184:
                    for word in sentence.split():
                        n = len(model.bert.encode(word, add_special_tokens=False).ids)
                        if pending and size + n > 184:
                            result.append(
                                {
                                    "title": title,
                                    "page": page,
                                    "text": " ".join(pending),
                                }
                            )
                            pending, size = [], 0
                        pending.append(word)
                        size += n
                else:
                    pending.append(sentence)
                    size += len(offsets)
            if pending:
                result.append({"title": title, "page": page, "text": " ".join(pending)})
            if len(result) > 400:
                raise ValueError("Too many passages. Try a smaller document.")
    if not result:
        raise ValueError("No readable text. Scanned images need OCR before upload.")
    return result


def rank_key(hit):
    return (
        hit["score"] >= REVIEW_THRESHOLD,
        hit["score"] >= THRESHOLD,
        hit["rank_score"],
    )


def normalized(text):
    return " " + " ".join(re.findall(r"\w+", text.casefold())) + " "


def select_sentences(model, query, draft, hit):
    sentences = split_sentences(hit["text"])
    # An option repeated from the question without support in the source can bias selection.
    suggestion = normalized(draft)
    echo = bool(
        suggestion.strip()
        and suggestion in normalized(query)
        and suggestion not in normalized(hit["text"])
    )
    if echo:
        vectors = model.embed([query] + sentences)
        scores = vectors[1:] @ vectors[0]
    else:
        vectors = model.embed(
            [query, draft or query] + [hit["title"] + ". " + s for s in sentences]
        )
        scores = vectors[2:] @ (0.5 * vectors[0] + 0.5 * vectors[1])
    width = min(2, len(sentences))
    first = int(
        np.argmax(
            [scores[i : i + width].mean() for i in range(len(sentences) - width + 1)]
        )
    )
    return sentences[first : first + width], echo


class Library:
    def __init__(self, model, demo=True):
        self.model = model
        self.docs = {}
        self.rebuild()
        if demo:
            for file in sorted(DEMO.glob("*.txt")):
                self.add(file.name, file.read_bytes(), demo=True)

    def add(self, name, data, demo=False):
        if name in self.docs:
            raise ValueError(
                "This name is already in the library. Rename the file or remove the old copy."
            )
        parts = chunks(self.model, name, data, demo=demo)
        if len(parts) + len(self.parts) > 1200:
            raise ValueError(
                "The demo library holds 1,200 passages. Remove a file first."
            )
        vectors = self.model.embed([p["title"] + ". " + p["text"] for p in parts])
        for i, p in enumerate(parts):
            p.update(file=name, number=i + 1)
        self.docs[name] = {"parts": parts, "vectors": vectors, "demo": demo}
        self.rebuild()

    def rebuild(self):
        self.index = faiss.IndexFlatIP(384)
        self.parts = []
        for doc in self.docs.values():
            self.index.add(doc["vectors"])
            self.parts.extend(doc["parts"])

    def search(self, query, scope="all", k=3):
        if k <= 0 or not self.parts:
            return []
        vector = self.model.embed([query])
        scores, ids = self.index.search(vector, len(self.parts))
        hits = []
        for i, score in zip(ids[0], scores[0]):
            part = self.parts[i]
            demo = self.docs[part["file"]]["demo"]
            if (
                scope == "all"
                or (scope == "uploads" and not demo)
                or scope == part["file"]
            ):
                hits.append(dict(part, score=float(score)))
                if len(hits) == max(3, k):
                    break
        # Resolve near ties within confidence bands. Raw cosine always controls abstention.
        terms = set(re.findall(r"\b\w{5,}\b", query.casefold()))
        for h in hits:
            text = (h["title"] + " " + h["text"]).casefold()
            overlap = len(terms.intersection(re.findall(r"\b\w{5,}\b", text)))
            h["rank_score"] = h["score"] + 0.05 * overlap / max(1, len(terms))
        hits[:3] = sorted(hits[:3], key=rank_key, reverse=True)
        return hits[:k]

    def answer(self, query, scope="all", reference=None, *, top_k=None):
        start = perf_counter()
        out = self.answer_batch([query], scope, top_k=top_k)[0]
        out["ms"] = round(1000 * (perf_counter() - start))
        if reference and out["summary"]:
            passages = [out["hits"][i]["text"] for i in out["context_indices"]]
            out["nll"] = self.model.nll(self.model.context(query, passages), reference)
        return out

    def answer_batch(self, queries, scope="all", *, top_k=None):
        """Up to four independent questions. Fixed k uses all k hits, auto excludes distant matches."""
        if top_k is not None and (type(top_k) is not int or not 1 <= top_k <= 3):
            raise ValueError("Choose 1, 2 or 3 context passages.")
        if not 1 <= len(queries) <= 4:
            raise ValueError("Provide one to four questions.")
        results, active, prompts = [], [], []
        for query in queries:
            hits = self.search(query, scope)
            out = {
                "query": query,
                "hits": hits,
                "summary": "",
                "draft": "",
                "selected": [],
                "threshold": THRESHOLD,
                "context_count": 0,
                "review": bool(
                    hits and THRESHOLD <= hits[0]["score"] < REVIEW_THRESHOLD
                ),
            }
            results.append(out)
            if not hits or hits[0]["score"] < THRESHOLD:
                continue
            if top_k is None:
                floor = max(THRESHOLD, hits[0]["score"] - 0.12)
                evidence = [h for h in hits if h["score"] >= floor]
            else:
                evidence = hits[:top_k]
            out["context_count"] = len(evidence)
            out["context_indices"] = [i for i, h in enumerate(hits) if h in evidence]
            prompts.append((query, [h["text"] for h in evidence]))
            active.append(out)
        if active:
            drafts = self.model.generate_batch(self.model.context_batch(prompts))
            for out, draft in zip(active, drafts, strict=True):
                selected, echo = select_sentences(
                    self.model, out["query"], draft, out["hits"][0]
                )
                out.update(
                    selected=selected,
                    summary=" ".join(selected),
                    draft=draft,
                    ignored_echo=echo,
                )
        return results
