import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

def load(name):
    spec=importlib.util.spec_from_file_location(name, Path(__file__).with_name(name+'.py'))
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module
prepare=load('prepare-release')
deploy=load('deploy-business-landing')
SHA='a'*40

class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name); self.source=self.root/'artifact'; self.source.mkdir()
        for route in ('',*prepare.PRODUCTS):
            folder=self.source/route; (folder/'assets').mkdir(parents=True,exist_ok=True)
            (folder/'assets/app.js').write_text('app')
            url='/' + (route+'/' if route else '')+'assets/app.js'
            (folder/'index.html').write_text('<script src="'+url+'"></script>')
        prepare.prepare(self.source,SHA)
    def test_routes_and_version(self):
        with patch.object(deploy,'WORKSPACE',self.source): deploy.validate(self.source,SHA)
        self.assertIn('https://bizdara.com/about', (self.source/'about/index.html').read_text())
        self.assertIn('https://bizdara.com/', (self.source/'index.html').read_text())
    def test_missing_asset_blocks_activation(self):
        (self.source/'assets/app.js').unlink()
        with patch.object(deploy,'WORKSPACE',self.source),self.assertRaises(ValueError):deploy.validate(self.source,SHA)
    def test_wrong_commit_and_directory_rejected(self):
        with patch.object(deploy,'WORKSPACE',self.source),self.assertRaises(ValueError):deploy.validate(self.source,'b'*40)
        with self.assertRaises(ValueError):deploy.validate(self.source,SHA)
    def test_failed_health_restores_previous_release(self):
        base=self.root/'site'; previous=base/'releases/old'; previous.mkdir(parents=True)
        (previous/'index.html').write_text('old'); (base/'current').symlink_to(previous,target_is_directory=True)
        with patch.object(deploy,'WORKSPACE',self.source),patch.object(deploy,'BASE',base),patch.object(deploy,'smoke',side_effect=ValueError('failed')):
            with self.assertRaises(ValueError):deploy.deploy(self.source,SHA)
        self.assertEqual((base/'current').resolve(),previous)
        self.assertTrue(list((base/'backups').glob('*.json')))
    def test_success_records_release_and_preserves_old_assets(self):
        base=self.root/'site'; previous=base/'releases/old'; previous.mkdir(parents=True)
        (previous/'old.js').write_text('old'); (base/'current').symlink_to(previous,target_is_directory=True)
        with patch.object(deploy,'WORKSPACE',self.source),patch.object(deploy,'BASE',base),patch.object(deploy,'smoke'):
            deploy.deploy(self.source,SHA)
        self.assertEqual((base/'current/VERSION').read_text().strip(),SHA)
        self.assertTrue((base/'current/old.js').is_file())
        self.assertTrue((base/'deployment.json').is_file())
if __name__=='__main__':unittest.main()
