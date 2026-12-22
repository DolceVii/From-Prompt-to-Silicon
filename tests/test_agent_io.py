from nlp_agent_io import execute,TOOLS
import unittest
class TestAgentIO(unittest.TestCase):
 def test_no_write_without_approval(self):
  with self.assertRaises(PermissionError):execute(None,'gpio_write',{'node':1,'pin':3,'value':1})
 def test_invalid_args_before_serial(self):
  with self.assertRaises(ValueError):execute(None,'gpio_write',{'node':1,'pin':255,'value':1},allow_write=True)
 def test_tool_schema(self):
  self.assertEqual(len({t['name'] for t in TOOLS}),len(TOOLS));self.assertTrue(any(t['name']=='onewire_search' for t in TOOLS))
