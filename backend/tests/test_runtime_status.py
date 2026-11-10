"""本地 HTTP 探测避免无关 TLS 初始化，HTTPS 仍验证证书。"""
import unittest
from unittest.mock import AsyncMock, Mock, patch

from app.config import settings
from app.services import runtime_status


class RuntimeStatusTests(unittest.IsolatedAsyncioTestCase):
    async def test_storage_probe_initializes_tls_only_for_https(self):
        for secure in (False, True):
            with self.subTest(secure=secure):
                client = AsyncMock()
                client.__aenter__.return_value = client
                client.get.return_value = Mock()
                with patch.object(settings, 'MINIO_SECURE', secure), \
                     patch.object(runtime_status.httpx, 'AsyncClient', return_value=client) as factory:
                    await runtime_status._check_storage()
                self.assertEqual(factory.call_args.kwargs['verify'], secure)
                self.assertEqual(factory.call_args.kwargs['trust_env'], False)
                scheme = 'https' if secure else 'http'
                client.get.assert_awaited_once_with(f'{scheme}://{settings.MINIO_ENDPOINT}/minio/health/ready')
