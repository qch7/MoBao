import asyncio
import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psycopg2
import torch
from pgvector.psycopg2 import register_vector
from sqlalchemy.engine import make_url

from app.config import settings
from app.models import FileType
from app.services.file_parser_service import file_parser_service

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


class PDFPageSearchService:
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
        return str(Path(__file__).resolve().parents[1] / "test" / "rag" / "colqwen2-v1.0-merged")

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
            "Information retrieval started | tool=search_pdf_pages | query=%s | top_k=%s | grade=%s | subject=%s | prefer_vector=%s",
            query,
            top_k,
            grade,
            subject,
            prefer_vector,
        )
        if not query.strip():
            return "PDF page search failed: query cannot be empty."

        vector_error = None
        results: list[PDFPageSearchResult] = []
        if prefer_vector:
            try:
                results = await asyncio.to_thread(
                    self._vector_search_sync,
                    query,
                    top_k,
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
                    top_k,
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

        payload = {
            "query": query,
            "grade": grade,
            "subject": subject,
            "results": [item.to_dict() for item in results],
        }
        output = json.dumps(payload, ensure_ascii=False, indent=2)
        logger.info(
            "Information retrieval finished | tool=search_pdf_pages | result_count=%s | result_preview=%s",
            len(results),
            output[:300],
        )
        return output

    async def inspect_pdf_page_image(self, image_path: str) -> str:
        logger.info(
            "Information retrieval started | tool=inspect_pdf_page_image | image_path=%s",
            image_path,
        )
        if not image_path:
            return "Image inspection failed: image_path cannot be empty."
        if not os.path.exists(image_path):
            return f"Image inspection failed: file not found: {image_path}"
        result = await file_parser_service.parse_file(image_path, FileType.IMAGE)
        logger.info(
            "Information retrieval finished | tool=inspect_pdf_page_image | result_length=%s | result_preview=%s",
            len(result),
            result[:200],
        )
        return result


pdf_page_search_service = PDFPageSearchService()
