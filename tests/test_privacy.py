import unittest, pathlib, sys, tempfile, json, re, ast
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import main, portfolio_tools as pt, validador
class Privacy(unittest.TestCase):
 def test_empty_credentials(self):
  for section in json.loads((ROOT/'config/keys.example.json').read_text(encoding="utf-8")).values():
   self.assertTrue(all(v=='' for v in section.values()))
 def test_config_inventory(self):
  self.assertEqual({p.name for p in (ROOT/'config').iterdir()},{'keys.example.json'})
 def test_private_defaults(self):
  for name in ['youtube_upload','modo_rapido','pipeline_completo']:
   tree=ast.parse((ROOT/(name+'.py')).read_text(encoding="utf-8")); self.assertTrue(any(isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='PRIVACIDADE' for t in n.targets) and isinstance(n.value,ast.Constant) and n.value.value=='private' for n in tree.body))
 def test_cleanup_cancel(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d); f=p/'sample.txt';f.touch()
   with patch.object(main,'DIR_INPUT',p),patch('builtins.input',return_value='n'): main.limpar_input()
   self.assertTrue(f.exists())
 def test_cleanup_confirm(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d); f=p/'sample.txt';f.touch()
   with patch.object(main,'DIR_OUTPUT',p),patch('builtins.input',return_value='s'): main.limpar_output()
   self.assertFalse(f.exists())
 def test_cache_cancel(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d); c=p/'_cache';c.mkdir()
   with patch.object(pt,'DIR_INPUT',p),patch('builtins.input',return_value='n'): pt.limpar_cache()
   self.assertTrue(c.exists())
 def test_cache_confirm(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d); c=p/'_cache';c.mkdir()
   with patch.object(pt,'DIR_INPUT',p),patch('builtins.input',return_value='s'): pt.limpar_cache()
   self.assertFalse(c.exists())
 def test_module_count(self): self.assertEqual(len(list(ROOT.glob('*.py'))),24)
 def test_dispatch(self):
  s=(ROOT/'main.py').read_text(encoding="utf-8"); self.assertIn('gerar_video_promocional.py',s); self.assertTrue((ROOT/'narration_shorts.py').exists())
 def test_no_common_secret_patterns(self):
  pattern=re.compile(r'AIza[\w-]{35}|sk-(?:proj-)?[\w-]{20,}|UC[\w-]{22}|GOCSPX-[\w-]{15,}|[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}')
  for p in ROOT.glob('*.py'): self.assertIsNone(pattern.search(p.read_text(encoding="utf-8")),p.name)
