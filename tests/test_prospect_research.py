import tempfile
import unittest
from pathlib import Path

from prospect_research import Prospect, ProspectResearch


class ProspectResearchTests(unittest.TestCase):
    def test_store_evidence_and_generate_unsent_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            research = ProspectResearch(Path(tmp) / "leads.sqlite3")
            prospect_id = research.add(Prospect(
                name="RegalArte",
                area="Chile 28, Villa Luzuriaga",
                category="librería, juguetería y regalería",
                evidence="La web pública informa rubros, WhatsApp e Instagram.",
                evidence_url="https://regalartejuguetes.com.ar/",
                public_contact="WhatsApp e Instagram publicados",
                hypothesis="Podría servirle un paquete de publicaciones promocionales; necesidad no validada.",
            ))
            prospect = research.get(prospect_id)
            self.assertEqual(prospect["name"], "RegalArte")
            self.assertEqual(research.fit_score(prospect), 4)
            draft = research.proposal_draft(prospect)
            self.assertIn("tres publicaciones", draft)
            self.assertIn("no hay compromiso", draft)
            post = research.product_post(prospect, "Burbujero dinosaurios Ditoys", 9900)
            self.assertIn("$9,900", post)
            self.assertIn("Consultá disponibilidad", post)
            self.assertIn("\n", post)
            self.assertNotIn("\\n", post)
            with self.assertRaises(ValueError):
                research.product_post(prospect, "Producto", 0)
            self.assertEqual(prospect["status"], "candidate")

    def test_requires_source_evidence_and_valid_status(self):
        with self.assertRaises(ValueError):
            Prospect("", "Villa Luzuriaga", "comercio", "evidence", "https://example.com").validate()
        with self.assertRaises(ValueError):
            Prospect("Local", "Villa Luzuriaga", "comercio", "evidence", "https://example.com",
                     status="auto_contacted").validate()

    def test_missing_prospect_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            research = ProspectResearch(Path(tmp) / "leads.sqlite3")
            with self.assertRaises(KeyError):
                research.get(999)


if __name__ == "__main__":
    unittest.main()
