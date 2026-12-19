"""Run with python -m unittest discover -s tests from backend."""
import unittest
from io import BytesIO

from docx import Document
from fastapi import HTTPException
from pypdf import PdfReader

from app.layouts import LAYOUTS, catalog
from app.pdf_export import SECTIONS
from app.resume import render_pdf


class TemplateTests(unittest.TestCase):
    def test_catalog_and_exports(self):
        self.assertEqual(len(catalog()), 10)
        entries = {
            "summary": "Developed a task tracker.",
            "education": "College, Chennai\t2024 - 2028\nB.Tech",
            "skills": "Languages: Java, C++",
            "experience": "Company - Intern\t2025\nBuilt an API.",
            "projects": "Project - Task planner\t2026\nStored data.",
            "achievements": "HTML course | May 2025",
            "additional details": "Tamil",
        }
        row = dict(candidate="Test Student", contact="test@example.invalid",
                   lines=[dict(section=k, supported=True, text=v) for k, v in entries.items()])
        for key, layout in LAYOUTS.items():
            with self.subTest(template=key):
                pdf = PdfReader(BytesIO(render_pdf(row, "pdf", key)))
                word = Document(BytesIO(render_pdf(row, "docx", key)))
                for text in (" ".join(page.extract_text() for page in pdf.pages),
                             "\n".join(p.text for p in word.paragraphs)):
                    order = [text.index(SECTIONS[k]) for k in layout.order]
                    self.assertEqual(order, sorted(order))
                    for phrase in ("TEST STUDENT", "May 2025", "HTML course", "2026",
                                   "Stored data.", "Tamil", "Java, C++", "Built an API."):
                        self.assertIn(phrase, text)

    def test_unknown_layout(self):
        with self.assertRaises(HTTPException) as error:
            render_pdf({}, "pdf", "unknown")
        self.assertEqual(error.exception.status_code, 422)
