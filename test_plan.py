import unittest, random
from plan import Clip, plan


def mk(i, start, length=900, stream=("A", 1), **opts):
    return Clip(i, start, start + length, stream, **opts)


class Cases(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(plan([]), [])

    def test_gap(self):
        a = [mk(1, 0), mk(2, 3900), mk(3, 7801)]
        b = plan(a)
        self.assertEqual(b[0]["offsets"], [(0, 900), (3900, 4800)])
        self.assertEqual(len(b), 2)

    def test_protect(self):
        a = [mk(i, i * 1000, protect=i == 2) for i in range(5)]
        self.assertEqual([g["ids"] for g in plan(a)], [[0, 1], [2], [3, 4]])

    def test_source(self):
        a = [
            mk(1, 0),
            mk(2, 1000, stream=("B", 1)),
            mk(3, 2000, stream=("B", 1), boundary=True),
        ]
        self.assertEqual(len(plan(a)), 3)

    def test_overlap(self):
        self.assertEqual(len(plan([mk(1, 0, decoded_ms=1420), mk(2, 1000)])), 2)

    def test_invalid(self):
        for a in [[mk(1, 0), mk(1, 1000)], [mk(1, 0, -1)], [mk(1, 0, decoded_ms=0)]]:
            with self.assertRaises(ValueError):
                plan(a)

    def test_duration(self):
        b = plan([mk(1, 0, 33000), mk(2, 33000), mk(3, 33900)])
        self.assertTrue(b[0]["oversize"])
        self.assertEqual(b[0]["stop"], 33000)
        self.assertEqual(len(b), 2)

    def test_order(self):
        r = random.Random(34)
        for _ in range(150):
            a = []
            t = 0
            for i in range(90):
                c = mk(i, t, r.randrange(10, 15001), protect=(i % 18 == 0))
                a.append(c)
                t = c.end + r.randrange(0, 3400)
            b = plan(a)
            self.assertEqual([i for u in b for i in u["ids"]], list(range(len(a))))
            for g in b:
                self.assertLessEqual(g["stop"] - g["start"], 29800)
                for i, (l, h) in zip(g["ids"], g["offsets"]):
                    self.assertEqual(
                        (g["start"] + l, g["start"] + h), (a[i].start, a[i].end)
                    )
                    if a[i].protect:
                        self.assertEqual(len(g["ids"]), 1)


if __name__ == "__main__":
    unittest.main()
