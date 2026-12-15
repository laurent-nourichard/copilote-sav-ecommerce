from pathlib import Path
from rag_sav import rechercher_regles
from vision_produit import identifier_produit_depuis_indices


def _preparer_docs_temporaires(tmp_path: Path) -> Path:
    docs_dir = tmp_path / "docs_sav"
    docs_dir.mkdir(parents=True)

    (docs_dir / "cgv_archive.md").write_text(
        """---
document_id: CGV-DOM-ONE-HK-2024
version: 1.0
date_validite: 2024-01-01
statut: archive
---

## Livraison ancienne
Ancienne règle archivée sur 7 jours.
""",
        encoding="utf-8",
    )

    (docs_dir / "cgv_dom_one_hk_2026.md").write_text(
        """---
document_id: CGV-DOM-ONE-HK-2026
version: 2.0
date_validite: 2026-01-01
statut: actif
---

## Livraison en 24h sur Hong Kong et barèmes autres zones
La livraison est assurée en 24h sur Hong Kong.
""",
        encoding="utf-8",
    )
    return docs_dir


def test_citation_valide_livraison_hong_kong(tmp_path: Path):
    docs_dir = _preparer_docs_temporaires(tmp_path)
    csv_vide = tmp_path / "catalogue_vide.csv"
    csv_vide.write_text("reference,code_sku\n", encoding="utf-8")

    citations = rechercher_regles(
        question="livraison 24h Hong Kong",
        top_k=3,
        docs_dir=docs_dir,
        csv_path=csv_vide,
    )
    assert len(citations) >= 1
    assert citations[0].document_id == "CGV-DOM-ONE-HK-2026"
    assert citations[0].version == "2.0"


def test_filtrage_version_archive_exclue(tmp_path: Path):
    docs_dir = _preparer_docs_temporaires(tmp_path)
    csv_vide = tmp_path / "catalogue_vide.csv"
    csv_vide.write_text("reference,code_sku\n", encoding="utf-8")

    citations = rechercher_regles(
        question="ancienne règle archivée 7 jours",
        top_k=3,
        docs_dir=docs_dir,
        csv_path=csv_vide,
    )
    assert all(c.document_id != "CGV-DOM-ONE-HK-2024" for c in citations)


def test_absence_source_declenche_escalade(tmp_path: Path):
    docs_dir = _preparer_docs_temporaires(tmp_path)
    csv_vide = tmp_path / "catalogue_vide.csv"
    csv_vide.write_text("reference,code_sku\n", encoding="utf-8")

    res = identifier_produit_depuis_indices(
        indices_visuels="xyz_inconnu_999999",
        docs_dir=docs_dir,
        csv_path=csv_vide,
    )
    assert res.identifie is False
    assert res.escalade_requise is True
    assert res.candidates == []