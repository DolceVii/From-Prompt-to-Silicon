import unittest
from unittest.mock import patch
from relay import host_relay
class LegacyReferenceGuardTests(unittest.TestCase):
    def test_execute_cli_refused_before_metadata_or_agent(self):
        with patch("relay.host_relay.Agent") as agent:
            with self.assertRaisesRegex(RuntimeError,"Legacy relay runtime is disabled"):
                host_relay.main(["--stage","DO-NOT-READ","--execute"])
            agent.assert_not_called()
    def test_constructor_refused_before_agent(self):
        with patch("relay.host_relay.Agent") as agent:
            with self.assertRaisesRegex(RuntimeError,"Legacy relay runtime is disabled"):
                host_relay.RelayHost("NOT-A-DEVICE",{},None,None)
            agent.assert_not_called()
