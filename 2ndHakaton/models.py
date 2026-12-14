"""Local CPU inference. All downloads are explicit, pinned and verified."""

import hashlib
import os
import shutil
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

HOME = Path(os.getenv("TRAILDESK_HOME", Path(__file__).parent / ".local")).resolve()
MODELS = HOME / "models"
REPOS = {
    "minilm": "Xenova/all-MiniLM-L6-v2/resolve/751bff37182d3f1213fa05d7196b954e230abad9",
    "t5": "Xenova/flan-t5-small/resolve/311454e83bc784267fd7eef5940ee854144abbec",
}
HASHES = {
    "minilm/model_quantized.onnx": "afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1",
    "minilm/tokenizer.json": "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0",
    "t5/decoder_model_quantized.onnx": "7f090cbd1281a9c896a070b424ceb18df45da6e78d16895a14c72387708db216",
    "t5/encoder_model_quantized.onnx": "968ce399b8dcdfd4c36833db51e9f78f327f7272ee9e2777fc2b3c8693208e90",
    "t5/tokenizer.json": "d7af4599a1914d04aaf44839418757f40ccca4c78033edeba369484978378335",
}


def verified(file, digest):
    if not file.exists():
        return False
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == digest


def prepare():
    for key, digest in HASHES.items():
        file = MODELS / key
        if verified(file, digest):
            continue
        file.parent.mkdir(parents=True, exist_ok=True)
        name, leaf = key.split("/")
        path = "onnx/" + leaf if leaf.endswith(".onnx") else leaf
        print("Downloading", key, flush=True)
        tmp = file.with_suffix(".part")
        with (
            urlopen(
                f"https://huggingface.co/{REPOS[name]}/{path}", timeout=90
            ) as response,
            tmp.open("wb") as out,
        ):
            shutil.copyfileobj(response, out)
        if not verified(tmp, digest):
            raise ValueError(f"Invalid download for {key}. Run python models.py again.")
        tmp.replace(file)


def session(name):
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    options.inter_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    return ort.InferenceSession(
        str(MODELS / (name + "_quantized.onnx")),
        options,
        providers=["CPUExecutionProvider"],
    )


class Models:
    def __init__(self):
        ort.disable_telemetry_events()
        self.bert = Tokenizer.from_file(str(MODELS / "minilm/tokenizer.json"))
        self.bert.enable_truncation(max_length=256)
        self.bert.enable_padding()
        self.embedder = session("minilm/model")
        self.t5 = Tokenizer.from_file(str(MODELS / "t5/tokenizer.json"))
        self.t5.no_padding()
        self.t5.enable_truncation(max_length=512)
        self.encoder = session("t5/encoder_model")
        self.decoder = session("t5/decoder_model")

    def embed(self, texts):
        vectors = []
        for start in range(0, len(texts), 4):
            batch = self.bert.encode_batch(texts[start : start + 4])
            ids = np.array([b.ids for b in batch], np.int64)
            mask = np.array([b.attention_mask for b in batch], np.int64)
            hidden = self.embedder.run(
                None,
                {
                    "input_ids": ids,
                    "attention_mask": mask,
                    "token_type_ids": np.zeros_like(ids),
                },
            )[0]
            pooled = (hidden * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
            vectors.append(
                pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9)
            )
        return np.vstack(vectors).astype("float32")

    def prompt_ids(self, query, passages):
        # Question-focused FLAN prompt. Reserve space for every selected passage and EOS.
        tail = self.t5.encode(query).ids[:160]
        tail[-1] = 1
        budget = 512 - len(tail)
        parts = [self.t5.encode(p, add_special_tokens=False).ids for p in passages]
        if sum(map(len, parts)) > budget:
            share = budget // len(parts)
            spare = budget - sum(min(share, len(p)) for p in parts)
            for i, part in enumerate(parts):
                take = min(len(part), share + spare)
                spare -= max(0, take - share)
                parts[i] = part[:take]
        return [token for part in parts for token in part] + tail

    def context(self, query, passages):
        return self.context_batch([(query, passages)])

    def context_batch(self, prompts):
        rows = [self.prompt_ids(q, passages) for q, passages in prompts]
        ids = np.zeros((len(rows), max(map(len, rows))), np.int64)
        mask = np.zeros_like(ids)
        for i, row in enumerate(rows):
            ids[i, : len(row)] = row
            mask[i, : len(row)] = 1
        hidden = self.encoder.run(None, {"input_ids": ids, "attention_mask": mask})[0]
        return {"encoder_attention_mask": mask, "encoder_hidden_states": hidden}

    def logits(self, state, ids):
        return self.decoder.run(
            ["logits"], dict(state, input_ids=np.array([ids], np.int64))
        )[0][0]

    def generate(self, state):
        return self.generate_batch(state)[0]

    def generate_batch(self, state):
        size = len(state["encoder_attention_mask"])
        rows = [[0] for _ in range(size)]
        done = [False] * size
        for _ in range(56):
            logits = self.decoder.run(
                ["logits"], dict(state, input_ids=np.array(rows, np.int64))
            )[0]
            for i, row in enumerate(rows):
                if done[i]:
                    row.append(0)
                    continue
                scores = logits[i, -1]
                for a, b, c in zip(row, row[1:], row[2:]):
                    if [a, b] == row[-2:]:
                        scores[c] = -np.inf
                token = int(scores.argmax())
                done[i] = token == 1
                row.append(token)
            if all(done):
                break
        return [
            self.t5.decode(row[1 : row.index(1) if 1 in row else None]).strip()
            for row in rows
        ]

    def nll(self, state, reference):
        targets = self.t5.encode(reference).ids
        logits = self.logits(state, [0] + targets[:-1]).astype("float64")
        losses = (
            np.logaddexp.reduce(logits, axis=1)
            - logits[np.arange(len(targets)), targets]
        )
        return float(losses.sum()), len(targets)


if __name__ == "__main__":
    prepare()
    print("Local models verified.")
