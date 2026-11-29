"""Only reviewed training assets are exposed, with correct compression/isolation headers."""
import hashlib,os,unittest
from unittest.mock import patch
import test_stabilization as support
from app.rpg.unity_training import MANIFEST,BUILD_ROOT

class UnityTrainingTests(unittest.TestCase):
 setUp=support.StabilizationTests.setUp
 tearDown=support.StabilizationTests.tearDown
 def path(self,asset):return '/rpg-training/'+MANIFEST['build_id']+'/'+asset
 def test_manifest_integrity_and_public_catalog_mode(self):
  for name,asset in MANIFEST['assets'].items():
   path=BUILD_ROOT/MANIFEST['build_id']/name
   self.assertEqual(path.stat().st_size,asset['bytes'])
   self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),asset['sha256'])
  data=self.client.get('/api/rpg/catalog').json()['unity_training']
  self.assertTrue(data['available']);self.assertFalse(data['career_sync']);self.assertEqual(data['mode'],'standalone_training')
 def test_brotli_wasm_headers_and_immutable_etag(self):
  name=next(n for n in MANIFEST['assets'] if n.endswith('.wasm.br'))
  response=self.client.head(self.path(name));self.assertEqual(response.status_code,200)
  self.assertEqual(response.headers['content-encoding'],'br');self.assertEqual(response.headers['content-type'],'application/wasm')
  self.assertEqual(int(response.headers['content-length']),MANIFEST['assets'][name]['bytes'])
  self.assertIn('immutable',response.headers['cache-control']);self.assertEqual(response.content,b'')
  cached=self.client.get(self.path(name),headers={'If-None-Match':response.headers['etag']});self.assertEqual(cached.status_code,304)
 def test_html_is_branded_no_store_and_restricted(self):
  r=self.client.get(self.path('index.html'));self.assertEqual(r.status_code,200);self.assertIn('TNG Boxing — David Training',r.text)
  self.assertEqual(r.headers['cache-control'],'no-store');self.assertIn("frame-ancestors 'self' https://tngos.tngboxinggym.com",r.headers['content-security-policy'])
  self.assertIn("connect-src 'self' blob:",r.headers['content-security-policy']);self.assertEqual(r.headers['x-content-type-options'],'nosniff')
  self.assertNotIn('unityContext(',r.text);self.assertNotIn('localStorage.getItem',r.text)
 def test_unknown_files_and_kill_switch(self):
  for asset in ['manifest.json','.env','../../main.py','Build/unknown.wasm.br']:
   self.assertEqual(self.client.get(self.path(asset)).status_code,404)
  self.assertEqual(self.client.get('/rpg-training/unknown/index.html').status_code,404)
  with patch.dict(os.environ,{'RPG_UNITY_TRAINING_ENABLED':'0'}):
   self.assertEqual(self.client.get(self.path('index.html')).status_code,404)
   self.assertFalse(self.client.get('/api/rpg/catalog').json()['unity_training']['available'])
