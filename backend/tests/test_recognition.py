from unittest import TestCase
from unittest.mock import patch

from app import jobs, resume
from app.job_analysis import analyse, rank
from app.project_reader import propose
from app.reading import classify
from app.skills import add_document_skills, group_skills


class Recognition(TestCase):
    def test_saved_scan_matches_and_renders_without_rewriting_evidence(self):
        for method in ("OCR", "Text + OCR"):
            row = classify("Successfully completed the course HTMLS5 - The Language issued on April 14, 2025", method)
            row.update(id="cert", filename="scan.pdf")
            with patch.object(jobs, "all_rows", side_effect=[[], [row]]):
                view = jobs.matches({"description": "Required: HTML"}, "demo")
            self.assertEqual(view["matches"][0]["skills"], ["HTML"])
            catalog = {}
            with patch.object(resume, "all_rows", side_effect=[[], [row]]):
                source = resume.facts("demo", ["cert"], catalog)["cert"]
            self.assertIn("HTML5", source["formal_text"])
            self.assertIn("html", catalog)
            self.assertIn("HTMLS5", row["excerpt"])

    def test_no_loose_ocr_matches(self):
        for method, text in [("Text", "HTMLS5"), ("OCR", "XHTMLS5"), ("OCR", "HTMLS50")]:
            row = dict(id="doc", filename="scan.pdf", method=method, excerpt=text)
            self.assertFalse(rank(analyse("Required: HTML")[1], [], [row]))
            catalog = {}
            add_document_skills(catalog, row)
            self.assertNotIn("html", catalog)

    def test_project_and_skill_aliases(self):
        for spelling in ("SpringBoot", "SPRING-BOOT", "Spring  Boot"):
            self.assertIn("Spring Boot", propose("Tools: " + spelling, "Demo")["tools"])
            requirements = analyse("Required: " + spelling)[1]
            project = dict(id="demo", tier="Normal", extracted={"tools": ["Spring Boot"]},
                           details={"title": "Demo", "tools": [spelling]})
            self.assertEqual(rank(requirements, [project], [])[0]["skills"], ["Spring Boot"])
            src = {"formal_text": "Demo (Spring Boot)", "skill_sources": {"spring boot": "pom.xml"}}
            self.assertTrue(resume.project_support(f"Demo ({spelling})", "projects", src))
            line = dict(id="line", section="skills", text=f"Backend: {spelling}, Spring Boot")
            group = group_skills([line], src["skill_sources"])[0]
            self.assertTrue(group["supported"])
            self.assertEqual(group["text"], f"Backend: {spelling}")

    def test_unsupported_skill_still_warns(self):
        project = dict(id="demo", tier="Normal", extracted={"tools": ["Java"]},
                       details={"title": "Demo", "tools": ["Java", "SpringBoot"]})
        self.assertFalse(rank(analyse("Required: Spring Boot")[1], [project], []))
        self.assertFalse(analyse("SpringBootcamp")[1])
        self.assertFalse(resume.project_support("Demo (SpringBoot, Rust)", "projects",
                         {"formal_text": "Demo (Spring Boot)", "skill_sources": {"spring boot": "pom.xml"}}))
