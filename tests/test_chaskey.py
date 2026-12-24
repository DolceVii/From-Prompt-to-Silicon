import unittest
from tools.chaskey import mac
class ChaskeyTest(unittest.TestCase):
    def test_iso_prefixes(self):
        key=bytes.fromhex('00112233445566778899aabbccddeeff')
        expected={0:'dd3e1849d6824555',1:'ed1da89ec93179ca',4:'4cf04960099949f3',15:'6a3ee3d35c043397',16:'d13970d7be9b2350',17:'32acd914bfda3bc8',48:'aa047f07c5ae8db4'}
        for n,tag in expected.items():
            self.assertEqual(mac(key, bytes(range(n)))[:8].hex(),tag)
if __name__=='__main__': unittest.main()
