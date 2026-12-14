import unittest
from io import BytesIO

from docx import Document
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app import create_app
from engine import Library, chunks
from models import Models


def sample_pdf():
    writer = PdfWriter()
    page = writer.add_blank_page(500, 500)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    stream.set_data(
        b"BT /F1 12 Tf 32 445 Td (Snowshoe rentals start in January.) Tj ET"
    )
    page[NameObject("/Contents")] = stream
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


class TestWorkspace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = Models()
        cls.lib = Library(cls.model)
        cls.client = create_app(cls.lib).test_client()
        cls.client.environ_base["HTTP_X_TRAILDESK"] = "1"

    def ask(self, query, scope="all"):
        return self.client.post("/api/search", json={"query": query, "scope": scope})

    def upload(self, name, data):
        return self.client.post("/api/upload", data={"file": (BytesIO(data), name)})

    def remove(self, name):
        return self.client.post("/api/remove", json={"name": name})

    def test_demo(self):
        self.assertEqual(len(self.client.get("/api/library").json), 6)
        answer = self.ask("Can I return a wet tent?").json
        self.assertEqual(answer["hits"][0]["title"], "Wet tents")
        self.assertEqual(len(answer["hits"]), 3)
        self.assertIn("Do not pack", answer["summary"])
        self.assertIn("Air-dry", answer["summary"])
        self.assertNotIn("draft", answer)
        self.assertIn(answer["summary"], answer["hits"][0]["text"])

    def test_reject(self):
        for name, data in [
            ("bad.pdf", b"not a pdf"),
            ("blank.txt", b" "),
            ("bad.docx", b"x"),
            ("bad.html", b"abc"),
        ]:
            self.assertEqual(self.upload(name, data).status_code, 400)
        self.assertEqual(self.ask(" ").status_code, 400)
        self.assertEqual(self.ask("test", "gone.txt").status_code, 400)
        self.assertEqual(self.remove("Gear rentals.txt").status_code, 400)
        response = self.upload("large.txt", b"x" * 5500000)
        response.request.environ["wsgi.input"].close()
        self.assertEqual(response.status_code, 413)

    def test_import_and_delete(self):
        doc = Document()
        doc.add_paragraph("Snowshoe rentals start in January.")
        buf = BytesIO()
        doc.save(buf)
        for ext, data in [
            ("txt", b"Snowshoe rentals start in January."),
            ("docx", buf.getvalue()),
            ("pdf", sample_pdf()),
        ]:
            name = "winter." + ext
            self.assertEqual(self.upload(name, data).status_code, 201)
            self.assertEqual(self.upload(name, data).status_code, 400)
            for scope in (name, "uploads"):
                res = self.ask("When do snowshoe rentals start?", scope).json
                self.assertIn("January", res["summary"])
                self.assertEqual([h["file"] for h in res["hits"]], [name])
            self.assertEqual(self.remove(name).status_code, 200)
            self.assertFalse(self.ask("snowshoe", "uploads").json["hits"])

    def test_no_match(self):
        self.assertFalse(self.ask("What is the WiFi password?").json["summary"])
        self.assertFalse(Library(self.model, False).answer("empty")["summary"])

    def test_long_text(self):
        parts = chunks(self.model, "long.txt", b"A sleeping bag. " * 190)
        self.assertGreater(len(parts), 3)
        self.assertEqual(sum(p["text"].count("sleeping") for p in parts), 190)

    def test_request_guard(self):
        self.assertEqual(
            self.client.post("/api/remove", headers={"X-TrailDesk": ""}).status_code,
            403,
        )
        self.assertEqual(
            self.client.get("/", headers={"Host": "other.org"}).status_code, 403
        )
