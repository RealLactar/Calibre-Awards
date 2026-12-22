import unittest
from types import SimpleNamespace
from unittest.mock import patch
from awards import background, cache


class QueueTests(unittest.TestCase):
    def tearDown(self):
        background.configure(False)

    def test_rotation_and_disabling(self):
        background.configure(True)
        a, b, c = [SimpleNamespace(SOURCE_KEY=k) for k in 'abc']
        calls = []

        def refresh(module, target):
            calls.append(module.SOURCE_KEY)
            if module is a:
                self.assertEqual(background.offer(a, None), 'in_progress')
                raise ValueError()
            if module is b:
                background.offer(a, None)

        for module in (a, b, c):
            self.assertEqual(background.offer(module, None), 'queued')
        self.assertEqual(background.offer(a, None), 'already_queued')
        background.configure(True, ['c'])
        with patch.object(background, '_refresh', side_effect=refresh):
            background._drain()
        self.assertEqual(calls, ['a', 'b', 'a'])

    def test_mixed_claims_preserve_order(self):
        op = dict(key='a', budget=cache._LookupRefreshBudget())
        token = cache._operation.set(op)
        try:
            self.assertTrue(cache.try_claim_stale_refresh('a'))
            self.assertFalse(cache.try_claim_stale_refresh('a'))
        finally:
            cache._operation.reset(token)
        self.assertEqual(op['decision'], 'mixed')
        self.assertEqual(op['refresh_attempts'], ['automatic', 'budget_deferred'])

    def test_manual_priority_drops_queued_duplicate(self):
        background.configure(True)
        module = SimpleNamespace(SOURCE_KEY='a')
        background.offer(module, None)
        background.manual_priority('a')
        self.assertFalse(background.pending('a'))

    def test_background_cannot_consume_new_manual_request(self):
        op = dict(key='a', background=True)
        token = cache._operation.set(op)
        try:
            with patch.object(cache, 'source_refresh_pending', return_value=True):
                self.assertFalse(cache.try_claim_stale_refresh('a'))
        finally:
            cache._operation.reset(token)
        self.assertEqual(op['decision'], 'superseded')
