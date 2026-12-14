import unittest, ast, pathlib, sys, os
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import main, validador, portfolio_tools, recortar_entrevista
class Local(unittest.TestCase):
 def test_compile(self):
  for p in ROOT.glob('*.py'): compile(p.read_text(encoding="utf-8"),str(p),'exec')
 def test_menu(self):
  import re
  s=(ROOT/'main.py').read_text(encoding="utf-8"); self.assertEqual(set(re.findall(r'print\("  \[([A-Z0-9])\]',s)),set('12345DHMS9EQVRFGZTICP678ABLKX0'))
 def test_targets(self):
  import re
  for n in re.findall(r'rodar\("([^"]+)"\)',(ROOT/'main.py').read_text(encoding="utf-8")): self.assertTrue((ROOT/n).is_file(),n)
 def test_time(self): self.assertEqual(recortar_entrevista.tempo_para_segundos('01:02:03'),3723)
 def test_key(self):
  with patch.dict(os.environ,{'GEMINI_API_KEY':'test-only'}): self.assertEqual(validador.get_key('gemini','api_key'),'test-only')
 def test_upload_cancel(self):
  with patch('builtins.input',return_value='n'), self.assertRaises(SystemExit): portfolio_tools.confirmar_upload()
 def test_upload_confirm(self):
  with patch('builtins.input',return_value='s'): portfolio_tools.confirmar_upload()
 def test_menu_exit(self):
  with patch('main.cabecalho'),patch('builtins.print'),patch('builtins.input',return_value='0'): main.main()
if __name__=='__main__': unittest.main()
