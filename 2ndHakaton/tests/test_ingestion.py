"""Checks for wrapped PDF/TXT lines and structured Word sections."""

import unittest
from io import BytesIO

from docx import Document
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app import create_app
from engine import Library, chunks
from models import Models


def pdfdata(lines):
    writer = PdfWriter()
    for page_lines in lines:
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
            (
                "BT /F1 12 Tf 32 445 Td "
                + " 0 -18 Td ".join("(" + line + ") Tj" for line in page_lines)
                + " ET"
            ).encode()
        )
        page[NameObject("/Contents")] = stream
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


def docxdata():
    doc = Document()
    doc.add_heading("Canoe rentals", level=1)
    doc.add_paragraph("Bookings start in May. The required deposit is $100.")
    doc.add_heading("Kayak rentals", level=1)
    doc.add_paragraph("Bookings start in June. The required deposit is $200.")
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


class TestIngestion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = Models()
        cls.library = Library(cls.model, demo=False)
        cls.client = create_app(cls.library).test_client()
        cls.client.environ_base["HTTP_X_TRAILDESK"] = "1"

    def upload(self, name, data):
        return self.client.post("/api/upload", data={"file": (BytesIO(data), name)})

    def search(self, name, query):
        response = self.client.post("/api/search", json={"query": query, "scope": name})
        self.assertEqual(response.status_code, 200)
        return response.json["summary"]

    def test_line_wrapping_must_keep_negation(self):
        pdf = pdfdata(
            [
                [
                    "For safety reasons, customers must never",
                    "send back a wet tent before drying it.",
                    "Wet tents are inspected after drying.",
                ]
            ]
        )
        cases = [
            ("Guide.pdf", pdf, "Can I send back a wet tent?", "never send back"),
            (
                "notes.txt",
                b"Do not\npack a wet tent. Please air-dry it first.",
                "Can I pack a wet tent?",
                "Do not pack",
            ),
        ]
        for name, data, query, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(self.upload(name, data).status_code, 201)
                self.assertIn(expected, self.search(name, query))

    def test_docx_sections(self):
        self.assertEqual(self.upload("Guide.docx", docxdata()).status_code, 201)
        self.assertIn(
            "$200",
            self.search("Guide.docx", "What deposit must I pay for a kayak rental?"),
        )
        self.assertIn(
            "May", self.search("Guide.docx", "When do canoe rental bookings start?")
        )

    def test_keep_one_sentence_near_boundary(self):
        sentence = "Do not " + "ever " * 44 + "pack a wet tent."
        text = ("A bag. " * 46 + sentence).encode()
        parts = chunks(self.model, "long.txt", text)
        self.assertTrue(any(sentence in p["text"] for p in parts))

    def test_invalid_json_response(self):
        for kw in (
            {"data": "oops"},
            {"data": "oops", "content_type": "application/json"},
        ):
            res = self.client.post("/api/search", **kw)
            self.assertIn(res.status_code, (400, 415))
            self.assertTrue(res.is_json)
            self.assertIn("error", res.json)

    def test_rejected_uploads_do_not_change_index(self):
        before = self.client.get("/api/library").json
        for data in (b"Day 1.\n\n" * 401, b"x" * 150001):
            self.assertEqual(self.upload("over.txt", data).status_code, 400)
        self.assertEqual(before, self.client.get("/api/library").json)

    def test_pdf_margins(self):
        doc = pdfdata(
            [
                [
                    "Store policies",
                    f"Details for region {i}.",
                    "Weekend pickup is free.",
                    "Support",
                ]
                for i in range(3)
            ]
        )
        parts = chunks(self.model, "shops.pdf", doc)
        self.assertEqual([p["page"] for p in parts], [1, 2, 3])
        self.assertTrue(
            all(
                "Store policies" not in p["text"] and "free" in p["text"] for p in parts
            )
        )
