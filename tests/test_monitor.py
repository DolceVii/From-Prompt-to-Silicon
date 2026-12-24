import unittest
from tools.monitor import Monitor

class MonitorTest(unittest.TestCase):
    def test_six_directions(self):
        m = Monitor()
        for a in (1,2,3):
            m.feed(f"RX 1 {a} 255 0",0)
            for b in (1,2,3):
                if a != b:
                    m.feed(f"RX 2 {a} {b} 7",1)
                    m.feed(f"TX 3 {b} {a} 7",2)
        self.assertEqual(m.hello,{1,2,3})
        self.assertEqual(m.missing(minimum=1),[])
        self.assertEqual(len(m.missing()),6)

    def test_unmatched_and_duplicate(self):
        m=Monitor()
        m.feed("RX 3 2 1 4",0)
        m.feed("RX 2 1 2 5",1)
        m.feed("RX 3 2 1 4",2)
        self.assertEqual(m.results,{})
        m.feed("RX 3 2 1 5",3)
        m.feed("RX 3 2 1 5",4)
        self.assertEqual(m.results,{(1,2):1})
        m.feed("RX 2 1 3 1",5)
        m.feed("RX 3 3 1 1",11)
        self.assertNotIn((1,3),m.results)

if __name__ == "__main__":
    unittest.main()
