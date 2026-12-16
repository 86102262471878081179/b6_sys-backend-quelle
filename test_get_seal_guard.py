import unittest
from fastapi.testclient import TestClient
import main

ROUTES = ['/stats', '/ledger/inspect', '/api/v1/wal/tail', '/api/v1/kingghost/shadows', '/api/v1/eselsbruecke/alle']

class GetSealGuardTests(unittest.TestCase):
    def setUp(self):
        self._old = main.EXPECTED_SEAL
        main.EXPECTED_SEAL = 'test-seal'
        self.client = TestClient(main.app, raise_server_exceptions=False)
    def tearDown(self):
        main.EXPECTED_SEAL = self._old
    def test_missing_or_wrong_seal_is_forbidden(self):
        for route in ROUTES:
            with self.subTest(route=route):
                self.assertEqual(self.client.get(route).status_code, 403)
                wrong = self.client.get(route, headers={'X-Seal': 'wrong'})
                self.assertEqual(wrong.status_code, 403)
                self.assertEqual(wrong.json(), {'status': '403_FORBIDDEN', 'detail': 'Invalid Seal'})
    def test_valid_seal_is_not_forbidden(self):
        for route in ROUTES:
            with self.subTest(route=route):
                ok = self.client.get(route, headers={'X-Seal': 'test-seal'})
                self.assertNotEqual(ok.status_code, 403)
    def test_health_stays_open(self):
        self.assertEqual(self.client.get('/health').status_code, 200)

if __name__ == '__main__':
    unittest.main()
