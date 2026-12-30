ALTER TABLE knowledge_documents ADD COLUMN IF NOT EXISTS indexed_chunk_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE knowledge_documents ADD COLUMN IF NOT EXISTS index_status VARCHAR(20) NOT NULL DEFAULT 'pending';
ALTER TABLE knowledge_documents ADD COLUMN IF NOT EXISTS index_error TEXT;
ALTER TABLE knowledge_documents ADD COLUMN IF NOT EXISTS embedding_model VARCHAR(500);
ALTER TABLE personal_library_documents ADD COLUMN IF NOT EXISTS indexed_chunk_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE personal_library_documents ADD COLUMN IF NOT EXISTS index_status VARCHAR(20) NOT NULL DEFAULT 'pending';
ALTER TABLE personal_library_documents ADD COLUMN IF NOT EXISTS index_error TEXT;
ALTER TABLE personal_library_documents ADD COLUMN IF NOT EXISTS embedding_model VARCHAR(500);

UPDATE knowledge_documents d SET
    chunk_count = (SELECT COUNT(*) FROM knowledge_chunks c WHERE c.doc_id = d.id),
    indexed_chunk_count = (SELECT COUNT(*) FROM knowledge_chunks c WHERE c.doc_id = d.id AND c.embedding IS NOT NULL);
UPDATE knowledge_documents SET
    index_status = CASE WHEN chunk_count > 0 AND chunk_count = indexed_chunk_count THEN 'ready' ELSE 'failed' END,
    index_error = CASE WHEN chunk_count > 0 AND chunk_count = indexed_chunk_count THEN NULL ELSE '历史索引不完整，请重建索引' END;

UPDATE personal_library_documents d SET
    chunk_count = (SELECT COUNT(*) FROM personal_library_chunks c WHERE c.doc_id = d.id),
    indexed_chunk_count = (SELECT COUNT(*) FROM personal_library_chunks c WHERE c.doc_id = d.id AND c.embedding IS NOT NULL);
UPDATE personal_library_documents SET
    index_status = CASE WHEN chunk_count > 0 AND chunk_count = indexed_chunk_count THEN 'ready' ELSE 'failed' END,
    index_error = CASE WHEN chunk_count > 0 AND chunk_count = indexed_chunk_count THEN NULL ELSE '历史索引不完整，请重建索引' END;
