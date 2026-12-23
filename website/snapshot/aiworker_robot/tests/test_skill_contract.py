





























    def test_garbage_parameters_are_a_failure_not_an_exception(self):
        for func, _ in CALLS:
            for params in ({'nonsense': 1}, {'speed': object()}, {'arm': 7}, {'inputs': {}}):
                out = func(None, **params)
                self.assertFalse(out['isdone'], (func.__name__, params, out))
                self.assertTrue(out['msg'])
