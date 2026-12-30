CREATE TABLE IF NOT EXISTS storage_cleanup (
    id UUID PRIMARY KEY,
    bucket VARCHAR(100) NOT NULL,
    object_name VARCHAR(1000) NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    error_message TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_storage_cleanup_object ON storage_cleanup(bucket, object_name);
