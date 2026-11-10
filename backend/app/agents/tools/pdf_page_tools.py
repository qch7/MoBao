import asyncio
import json
import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psycopg2
import torch
from pgvector.psycopg2 import register_vector
from sqlalchemy.engine import make_url
from sqlalchemy import select

from app.config import settings, BASE_DIR
from app.entity import FileType
from app.entity.db import DBRAGPage
from app.database import AsyncSessionLocal
from app.agents.services.file_parser_service import file_parser_service

logger = logging.getLogger(__name__)


@dataclass
class PDFPageSearchResult:
    file_name: str
    page_num: int
    image_path: str
    score: float
    search_mode: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "file_name": self.file_name,
            "page_num": self.page_num,
            "image_path": self.image_path,
            "score": round(float(self.score), 6),
            "search_mode": self.search_mode,
        }


@dataclass
class PDFQueryConstraints:
    page_num: int | None
    file_tokens: list[str]


def _extract_query_constraints(query: str) -> PDFQueryConstraints:
    normalized = re.sub(r"\s+", " ", query or "").strip()
    file_tokens: list[str] = []

    if "A版" in normalized or "（A版）" in normalized:
        file_tokens.append("A版")
    elif "B版" in normalized or "（B版）" in normalized:
        file_tokens.append("B版")

    volume_match = re.search(r"(选择性必修\s*第[一二三四五六七八九十]+册)", normalized)
    if volume_match:
        file_tokens.append(re.sub(r"\s+", " ", volume_match.group(1)).strip())

    book_only_match = re.search(r"(第[一二三四五六七八九十]+册)", normalized)
    if book_only_match and all(book_only_match.group(1) not in token for token in file_tokens):
        file_tokens.append(book_only_match.group(1))

    page_match = re.search(r"第\s*(\d+)\s*页", normalized)
    page_num = int(page_match.group(1)) if page_match else None

    deduped_tokens: list[str] = []
    for token in file_tokens:
        if token not in deduped_tokens:
            deduped_tokens.append(token)
    return PDFQueryConstraints(page_num=page_num, file_tokens=deduped_tokens)


def _normalize_match_text(value: str) -> str:
    return re.sub(r"[\s（）()·]", "", value or "").lower()


def _count_file_token_matches(file_name: str, file_tokens: list[str]) -> int:
    normalized_file_name = _normalize_match_text(file_name)
    return sum(1 for token in file_tokens if _normalize_match_text(token) in normalized_file_name)


def _rerank_results(
    results: list[PDFPageSearchResult],
    constraints: PDFQueryConstraints,
    top_k: int,
) -> list[PDFPageSearchResult]:
    if not results:
        return results

    ranked: list[tuple[tuple[Any, ...], PDFPageSearchResult]] = []
    for index, item in enumerate(results):
        file_match_count = _count_file_token_matches(item.file_name, constraints.file_tokens)
        has_all_file_tokens = bool(constraints.file_tokens) and file_match_count == len(constraints.file_tokens)
        page_distance = (
            abs(item.page_num - constraints.page_num)
            if constraints.page_num is not None
            else 10**9
        )
        exact_page = constraints.page_num is not None and item.page_num == constraints.page_num
        ranked.append(
            (
                (
                    0 if has_all_file_tokens else 1,
                    0 if exact_page else 1,
                    -file_match_count,
                    page_distance,
                    item.score if item.search_mode != "keyword" else -item.score,
                    index,
                ),
                item,
            )
        )

    ranked.sort(key=lambda pair: pair[0])
    return [item for _, item in ranked[:top_k]]


class PDFPageToolset:
    def __init__(self) -> None:
        self._model_cache: dict[str, Any] = {}
        self._processor_cache: dict[str, Any] = {}
        self._preload_attempted = False
        self._preload_error: str | None = None

    def _build_sync_db_config(self) -> dict[str, Any]:
        url = make_url(settings.DATABASE_URL)
        return {
            "host": url.host or "localhost",
            "port": url.port or 5432,
            "dbname": url.database,
            "user": url.username,
            "password": url.password,
        }

    def _get_model_path(self) -> str:
        if settings.PDF_SEARCH_MODEL_PATH:
            return settings.PDF_SEARCH_MODEL_PATH
        return str(Path(__file__).resolve().parents[2] / "models" /"colqwen2-v1.0-merged")

    def _connect(self):
        conn = psycopg2.connect(**self._build_sync_db_config())
        register_vector(conn)
        return conn

    def _load_model(self, model_path: str, device: str):
        cache_key = f"{model_path}:{device}"
        if cache_key in self._model_cache:
            return self._model_cache[cache_key], self._processor_cache[cache_key]
        from colpali_engine.models import ColQwen2, ColQwen2Processor

        model = ColQwen2.from_pretrained(
            model_path,
            torch_dtype=torch.bfloat16 if device == "cuda" else torch.float32,
            device_map=device,
        ).eval()
        processor = ColQwen2Processor.from_pretrained(
            model_path,
            use_fast=False,
            local_files_only=True,
        )
        self._model_cache[cache_key] = model
        self._processor_cache[cache_key] = processor
        return model, processor

    def _preload_model_sync(self) -> None:
        model_path = self._get_model_path()
        device = "cuda" if torch.cuda.is_available() else "cpu"
        self._load_model(model_path=model_path, device=device)

    async def preload_model(self) -> None:
        if self._preload_attempted and not self._preload_error:
            return
        self._preload_attempted = True
        logger.info("PDF page search model preload started")
        try:
            await asyncio.to_thread(self._preload_model_sync)
            self._preload_error = None
            logger.info("PDF page search model preload finished")
        except Exception as exc:
            self._preload_error = str(exc)
            logger.warning("PDF page search model preload skipped: %s", exc)

    def _encode_query(self, query: str, model_path: str) -> list[float]:
        device = "cuda" if torch.cuda.is_available() else "cpu"
        model, processor = self._load_model(model_path=model_path, device=device)
        inputs = processor.process_queries([query]).to(device)
        with torch.no_grad():
            token_embeddings = model(**inputs)[0]
        if token_embeddings.dim() == 3:
            query_vector = token_embeddings.mean(dim=1).squeeze(0)
        elif token_embeddings.dim() == 2:
            query_vector = token_embeddings.mean(dim=0)
        else:
            raise ValueError(f"Unexpected token_embeddings shape: {token_embeddings.shape}")
        return query_vector.cpu().float().numpy().tolist()

    def _vector_search_sync(
        self,
        query: str,
        top_k: int,
        patch_limit: int,
        grade: str | None,
        subject: str | None,
    ) -> list[PDFPageSearchResult]:
        query_vector = self._encode_query(query=query, model_path=self._get_model_path())
        with self._connect() as conn, conn.cursor() as cur:
            sql = """
                SELECT
                    pp.page_id,
                    pp.embedding <-> %s::vector AS distance,
                    d.file_name,
                    p.page_num,
                    p.image_path
                FROM page_patches pp
                JOIN pages p ON pp.page_id = p.id
                JOIN documents d ON p.doc_id = d.id
                WHERE 1=1
            """
            params: list[Any] = [query_vector]
            if grade:
                sql += " AND d.grade = %s"
                params.append(grade)
            if subject:
                sql += " AND d.subject = %s"
                params.append(subject)
            sql += " ORDER BY pp.embedding <-> %s::vector LIMIT %s"
            params.extend([query_vector, patch_limit])
            cur.execute(sql, tuple(params))
            rows = cur.fetchall()

        page_scores: dict[Any, list[float]] = {}
        page_info: dict[Any, tuple[str, int, str]] = {}
        for page_id, distance, file_name, page_num, image_path in rows:
            if page_id not in page_scores:
                page_scores[page_id] = []
                page_info[page_id] = (file_name, page_num, image_path or "")
            page_scores[page_id].append(float(distance))

        results: list[PDFPageSearchResult] = []
        for page_id, distances in page_scores.items():
            file_name, page_num, image_path = page_info[page_id]
            results.append(
                PDFPageSearchResult(
                    file_name=file_name,
                    page_num=page_num,
                    image_path=image_path,
                    score=sum(distances) / len(distances),
                    search_mode="vector",
                )
            )
        results.sort(key=lambda item: item.score)
        return results[:top_k]

    def _keyword_search_sync(
        self,
        query: str,
        top_k: int,
        grade: str | None,
        subject: str | None,
    ) -> list[PDFPageSearchResult]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name='pages' AND column_name='tsv'
                );
                """
            )
            has_tsv = cur.fetchone()[0]
            if not has_tsv:
                raise RuntimeError("pages.tsv column is missing")
            sql = """
                SELECT
                    d.file_name,
                    p.page_num,
                    p.image_path,
                    ts_rank(p.tsv, query) AS rank
                FROM pages p
                JOIN documents d ON p.doc_id = d.id,
                plainto_tsquery('simple', %s) AS query
                WHERE p.tsv @@ query
            """
            params: list[Any] = [query]
            if grade:
                sql += " AND d.grade = %s"
                params.append(grade)
            if subject:
                sql += " AND d.subject = %s"
                params.append(subject)
            sql += " ORDER BY rank DESC LIMIT %s"
            params.append(top_k)
            cur.execute(sql, tuple(params))
            rows = cur.fetchall()

        return [
            PDFPageSearchResult(
                file_name=file_name,
                page_num=page_num,
                image_path=image_path or "",
                score=float(rank),
                search_mode="keyword",
            )
            for file_name, page_num, image_path, rank in rows
        ]

    def _metadata_lookup_sync(
        self,
        file_tokens: list[str],
        page_num: int | None,
        top_k: int,
        grade: str | None,
        subject: str | None,
    ) -> list[PDFPageSearchResult]:
        if not file_tokens:
            return []

        with self._connect() as conn, conn.cursor() as cur:
            sql = """
                SELECT
                    d.file_name,
                    p.page_num,
                    p.image_path
                FROM pages p
                JOIN documents d ON p.doc_id = d.id
                WHERE 1=1
            """
            params: list[Any] = []
            if grade:
                sql += " AND d.grade = %s"
                params.append(grade)
            if subject:
                sql += " AND d.subject = %s"
                params.append(subject)
            for token in file_tokens:
                sql += " AND REPLACE(REPLACE(REPLACE(REPLACE(LOWER(d.file_name), ' ', ''), '（', ''), '）', ''), '·', '') LIKE %s"
                params.append(f"%{_normalize_match_text(token)}%")
            if page_num is not None:
                sql += " AND p.page_num = %s"
                params.append(page_num)
            sql += " ORDER BY p.page_num ASC LIMIT %s"
            params.append(top_k)
            cur.execute(sql, tuple(params))
            rows = cur.fetchall()

        return [
            PDFPageSearchResult(
                file_name=file_name,
                page_num=matched_page_num,
                image_path=image_path or "",
                score=0.0,
                search_mode="metadata",
            )
            for file_name, matched_page_num, image_path in rows
        ]

    async def search_pdf_pages(
        self,
        query: str,
        top_k: int = 3,
        grade: str | None = None,
        subject: str | None = None,
        prefer_vector: bool = True,
        patch_limit: int = 1000,
    ) -> str:
        logger.info(
            "Agent retrieval started | tool=search_pdf_pages | query=%s | top_k=%s | grade=%s | subject=%s | prefer_vector=%s",
            query,
            top_k,
            grade,
            subject,
            prefer_vector,
        )
        if not query.strip():
            return "PDF page search failed: query cannot be empty."

        constraints = _extract_query_constraints(query)
        if constraints.file_tokens and constraints.page_num is not None:
            try:
                metadata_results = await asyncio.to_thread(
                    self._metadata_lookup_sync,
                    constraints.file_tokens,
                    constraints.page_num,
                    top_k,
                    grade,
                    subject,
                )
                if metadata_results:
                    payload = {
                        "query": query,
                        "grade": grade,
                        "subject": subject,
                        "results": [item.to_dict() for item in metadata_results],
                    }
                    output = json.dumps(payload, ensure_ascii=False, indent=2)
                    logger.info(
                        "Agent retrieval finished | tool=search_pdf_pages | result_count=%s | result_preview=%s",
                        len(metadata_results),
                        output[:300],
                    )
                    return output
            except Exception as exc:
                logger.warning("PDF metadata lookup unavailable, fallback to retrieval search: %s", exc)

        vector_error = None
        results: list[PDFPageSearchResult] = []
        candidate_top_k = max(top_k, 20) if constraints.file_tokens or constraints.page_num is not None else top_k
        if prefer_vector:
            try:
                results = await asyncio.to_thread(
                    self._vector_search_sync,
                    query,
                    candidate_top_k,
                    patch_limit,
                    grade,
                    subject,
                )
            except Exception as exc:
                vector_error = exc
                logger.warning("PDF vector search unavailable, fallback to keyword search: %s", exc)
        if not results:
            try:
                results = await asyncio.to_thread(
                    self._keyword_search_sync,
                    query,
                    candidate_top_k,
                    grade,
                    subject,
                )
            except Exception as exc:
                logger.warning("PDF keyword search failed: %s", exc)
                if vector_error is not None:
                    return (
                        "PDF page search failed: vector search is unavailable and keyword search also failed. "
                        f"vector_error={vector_error}; keyword_error={exc}"
                    )
                return f"PDF page search failed: {exc}"

        results = _rerank_results(results, constraints, top_k)

        payload = {
            "query": query,
            "grade": grade,
            "subject": subject,
            "results": [item.to_dict() for item in results],
        }
        output = json.dumps(payload, ensure_ascii=False, indent=2)
        logger.info(
            "Agent retrieval finished | tool=search_pdf_pages | result_count=%s | result_preview=%s",
            len(results),
            output[:300],
        )
        return output

    async def inspect_pdf_page_image(
        self,
        image_path: str,
        llm_configs: dict[str, dict[str, Any]] | None = None,
    ) -> str:
        logger.info(
            "Agent retrieval started | tool=inspect_pdf_page_image | image_path=%s",
            image_path,
        )
        if not image_path:
            return "Image inspection failed: image_path cannot be empty."
        
        # 页面库由服务端登记，模型提供的路径必须精确匹配登记记录。
        async with AsyncSessionLocal() as db:
            registered = await db.scalar(select(DBRAGPage.image_path).where(DBRAGPage.image_path == image_path).limit(1))
        if not registered:
            return "Image inspection failed: page image is not registered."
        path = Path(registered)
        if not path.is_absolute():
            images_root = (BASE_DIR / "app/test/rag").resolve()
            path = (images_root / path).resolve()
            if not path.is_relative_to(images_root):
                return "Image inspection failed: invalid page image."
        try:
            await asyncio.to_thread(self._validate_page_image, path)
        except (OSError, ValueError):
            return "Image inspection failed: invalid or unavailable page image."
        result = await file_parser_service.parse_file(
            str(path),
            FileType.IMAGE,
            llm_configs=llm_configs,
        )
        logger.info(
            "Agent retrieval finished | tool=inspect_pdf_page_image | result_length=%s | result_preview=%s",
            len(result),
            result[:200],
        )
        return result

    @staticmethod
    def _validate_page_image(path: Path) -> None:
        from PIL import Image

        if path.stat().st_size > settings.MAX_UPLOAD_MB * 1024 * 1024:
            raise ValueError("page image exceeds size limit")
        with Image.open(path) as image:
            image.verify()


pdf_page_toolset = PDFPageToolset()
