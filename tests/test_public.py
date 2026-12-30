import pathlib,unittest
class Public(unittest.TestCase):
 def test_portable(self):
  for f in ('server.py','ApplyDesk.swift','build_mac.py'):
   self.assertFalse(any(x in pathlib.Path(f).read_text() for x in ('/Users/','anaconda','envs/myenv')),f)
