import csv
import math
import re
from pathlib import Path
from typing import Any
from schemas import CitationRegle

BASE_DIR = Path(__file__).resolve().parent
DOCS_DIR = BASE_DIR / "data" / "docs_sav"
CSV_PATH = BASE_DIR / "data" / "catalogue_dom_one_hk.csv"

SEUIL_SCORE_MIN = 0.35


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9àâäéèêëîïôöùûüç°]+", text.lower())


def _parse_md_frontmatter_and_sections(md_path: Path) -> list[dict[str, Any]]:
    raw = md_path.read_text(encoding="utf-8")
    meta = {
        "document_id": md_path.stem.upper(),
        "version": "1.0",
        "date_validite": "2026-01-01",
        "statut": "actif",
    }
    body = raw
    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) == 3:
            for line in parts[1].strip().splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip().lower()] = v.strip()
            body = parts[2]

    statut = meta.get("statut", "actif").strip().lower()
    if statut in {"archive", "archivé", "expire", "expiré", "obsolete", "obsolète"}:
        return []

    chunks: list[dict[str, Any]] = []
    current_section = "Introduction"
    current_lines: list[str] = []

    for line in body.splitlines():
        if line.startswith("## "):
            texte_bloc = "\n".join(current_lines).strip()
            if texte_bloc:
                chunks.append(
                    {
                        "document_id": meta["document_id"],
                        "section": current_section,
                        "version": meta["version"],
                        "date_validite": meta["date_validite"],
                        "statut": statut,
                        "texte": texte_bloc,
                    }
                )
            current_section = line[3:].strip()
            current_lines = []
        else:
            current_lines.append(line)

    texte_bloc = "\n".join(current_lines).strip()
    if texte_bloc:
        chunks.append(
            {
                "document_id": meta["document_id"],
                "section": current_section,
                "version": meta["version"],
                "date_validite": meta["date_validite"],
                "statut": statut,
                "texte": texte_bloc,
            }
        )
    return chunks


def _charger_chunks_catalogue(csv_path: Path = CSV_PATH) -> list[dict[str, Any]]:
    if not csv_path.exists():
        return []
    chunks: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader, start=1):
            ref = (row.get("reference") or "non_renseigne").strip()
            sku = (row.get("code_sku") or "non_renseigne").strip()
            desc = (row.get("description") or "non_renseigne").strip()
            cat = (row.get("categorie") or "non_renseigne").strip()
            cct = (row.get("cct") or "non_renseigne").strip()
            ugr = (row.get("ugr") or "non_renseigne").strip()
            ip_ik = (row.get("ip_ik") or "non_renseigne").strip()
            dims = (row.get("dimensions") or "non_renseigne").strip()
            gar = (row.get("garantie") or "non_renseigne").strip()
            page = (row.get("page_pdf") or "non_renseigne").strip()

            texte = (
                f"Réf {ref} (SKU {sku}) — {desc} | Catégorie: {cat} | "
                f"CCT: {cct} | UGR: {ugr} | IP/IK: {ip_ik} | Dimensions: {dims} | "
                f"Garantie: {gar} | Page PDF: {page}"
            )
            chunks.append(
                {
                    "document_id": "CAT-DOM-ONE-HK-2026",
                    "section": f"Réf {ref} (Page {page})",
                    "version": "2026.1",
                    "date_validite": "2026-01-01",
                    "statut": "actif",
                    "texte": texte,
                    "reference": ref,
                    "code_sku": sku,
                    "row_index": idx,
                }
            )
    return chunks


def charger_corpus_actif(
    docs_dir: Path = DOCS_DIR, csv_path: Path = CSV_PATH
) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    if docs_dir.exists():
        for md_file in sorted(docs_dir.glob("*.md")):
            chunks.extend(_parse_md_frontmatter_and_sections(md_file))
    chunks.extend(_charger_chunks_catalogue(csv_path))
    return chunks


def _score_lexical(query_tokens: list[str], doc_tokens: list[str], query_raw: str, doc_text: str) -> float:
    if not query_tokens or not doc_tokens:
        return 0.0
    doc_set = set(doc_tokens)
    overlap = sum(1 for tok in set(query_tokens) if tok in doc_set)
    base = overlap / max(len(set(query_tokens)), 1)

    # Bonus fort pour correspondance exacte de référence numérique ou code SKU
    exact_codes = re.findall(r"\b(?:domone-\d+|\d{4,7}|ip\d{2}|ik\d{2}|ugr\s*<?\s*\d+)\b", query_raw.lower())
    bonus_exact = 0.0
    doc_lower = doc_text.lower()
    for code in set(exact_codes):
        if code in doc_lower:
            bonus_exact += 0.35

    return min(1.0, base * 0.75 + bonus_exact)


def _score_semantique_local(query_tokens: list[str], doc_tokens: list[str]) -> float:
    if not query_tokens or not doc_tokens:
        return 0.0
    # Cosinus pondéré sur fréquences de termes locales (déterministe, gratuit, sans réseau)
    tf_q: dict[str, int] = {}
    for t in query_tokens:
        tf_q[t] = tf_q.get(t, 0) + 1
    tf_d: dict[str, int] = {}
    for t in doc_tokens:
        tf_d[t] = tf_d.get(t, 0) + 1

    dot = sum(tf_q[t] * tf_d[t] for t in tf_q if t in tf_d)
    norm_q = math.sqrt(sum(v * v for v in tf_q.values()))
    norm_d = math.sqrt(sum(v * v for v in tf_d.values()))
    if norm_q == 0.0 or norm_d == 0.0:
        return 0.0
    return dot / (norm_q * norm_d)


def _rerank_candidats(
    question: str,
    candidats: list[tuple[float, dict[str, Any]]],
    top_k: int,
    seuil_min: float = SEUIL_SCORE_MIN,
) -> list[CitationRegle]:
    q_tokens = _tokenize(question)
    reclasses: list[tuple[float, dict[str, Any]]] = []

    for score_hybride, chunk in candidats:
        texte = chunk["texte"]
        section = chunk["section"]
        d_tokens = _tokenize(f"{section} {texte}")
        # Re-scoring déterministe pondérant la précision sur la section et les termes exacts
        exact_hits = sum(1 for tok in set(q_tokens) if tok in set(d_tokens))
        ratio_hits = exact_hits / max(len(set(q_tokens)), 1)
        score_rerank = round(min(1.0, 0.55 * score_hybride + 0.45 * ratio_hits), 4)
        reclasses.append((score_rerank, chunk))

    reclasses.sort(key=lambda item: item[0], reverse=True)
    if not reclasses or reclasses[0][0] < seuil_min:
        return []

    citations: list[CitationRegle] = []
    for score, chunk in reclasses[:top_k]:
        if score < seuil_min:
            continue
        extrait = chunk["texte"].strip()
        if len(extrait) < 10:
            extrait = f"{chunk['section']} — {extrait}"
        citations.append(
            CitationRegle(
                document_id=chunk["document_id"],
                section=chunk["section"],
                version=chunk["version"],
                date_validite=chunk["date_validite"],
                extrait=extrait[:600],
                score_pertinence=score,
            )
        )
    return citations


def rechercher_regles(
    question: str,
    top_k: int = 3,
    docs_dir: Path = DOCS_DIR,
    csv_path: Path = CSV_PATH,
    seuil_min: float = SEUIL_SCORE_MIN,
) -> list[CitationRegle]:
    chunks = charger_corpus_actif(docs_dir=docs_dir, csv_path=csv_path)
    if not chunks:
        return []

    q_tokens = _tokenize(question)
    if not q_tokens:
        return []

    candidats: list[tuple[float, dict[str, Any]]] = []
    for chunk in chunks:
        doc_tokens = _tokenize(f"{chunk['document_id']} {chunk['section']} {chunk['texte']}")
        s_sem = _score_semantique_local(q_tokens, doc_tokens)
        s_lex = _score_lexical(q_tokens, doc_tokens, question, chunk["texte"])
        score_hybride = 0.5 * s_sem + 0.5 * s_lex
        if score_hybride > 0.0:
            candidats.append((score_hybride, chunk))

    candidats.sort(key=lambda item: item[0], reverse=True)
    top_candidats = candidats[:10]
    return _rerank_candidats(question, top_candidats, top_k=top_k, seuil_min=seuil_min)