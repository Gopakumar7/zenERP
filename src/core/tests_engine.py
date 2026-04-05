
import os
import json
import shutil
import tempfile
from pathlib import Path
from django.test import TestCase
from core.engine import Engine

class EngineTest(TestCase):
    def setUp(self):
        # Create a temporary directory for testing
        self.test_dir = Path(tempfile.mkdtemp())
        self.engine = Engine(base_dir=self.test_dir)

    def tearDown(self):
        # Remove the temporary directory after tests
        shutil.rmtree(self.test_dir)

    def _create_module(self, name, depends=None):
        """Helper to create a module folder with manifest.json"""
        mod_path = self.test_dir / name
        mod_path.mkdir()
        manifest = {
            "name": name,
            "depends": depends or []
        }
        with open(mod_path / 'manifest.json', 'w') as f:
            json.dump(manifest, f)
        return mod_path

    def _set_config(self, config_dict):
        """Helper to set modules_config.txt"""
        config_path = self.test_dir / 'modules_config.txt'
        with open(config_path, 'w') as f:
            for name, val in config_dict.items():
                f.write(f"{name}: {val}\n")

    def test_config_parsing(self):
        """Test that _load_config correctly parses Y/N flags"""
        self._set_config({
            'mod1': 'Y',
            'mod2': 'N',
            'mod3': 'y',
            'mod4': 'n'
        })
        config = self.engine._load_config()
        self.assertTrue(config['mod1'])
        self.assertFalse(config['mod2'])
        self.assertTrue(config['mod3'])
        self.assertFalse(config['mod4'])

    def test_basic_discovery(self):
        """Test that modules are discovered based on config"""
        self._create_module('inventory')
        self._create_module('sales')
        self._set_config({
            'inventory': 'Y',
            'sales': 'N'
        })
        
        active = self.engine.discover_modules()
        self.assertIn('inventory', active)
        self.assertNotIn('sales', active)

    def test_dependency_resolution(self):
        """Test that dependencies are automatically enabled"""
        # Sales depends on inventory
        self._create_module('inventory', depends=['core'])
        self._create_module('sales', depends=['inventory'])
        
        # Explicitly disable inventory, enable sales
        self._set_config({
            'inventory': 'N',
            'sales': 'Y'
        })
        
        active = self.engine.discover_modules()
        self.assertIn('sales', active)
        # Inventory should be enabled because sales depends on it
        self.assertIn('inventory', active)

    def test_recursive_dependency(self):
        """Test multi-level dependency resolution"""
        # mod_c -> mod_b -> mod_a
        self._create_module('mod_a')
        self._create_module('mod_b', depends=['mod_a'])
        self._create_module('mod_c', depends=['mod_b'])
        
        self._set_config({
            'mod_a': 'N',
            'mod_b': 'N',
            'mod_c': 'Y'
        })
        
        active = self.engine.discover_modules()
        self.assertIn('mod_c', active)
        self.assertIn('mod_b', active)
        self.assertIn('mod_a', active)

    def test_missing_config_fallback(self):
        """Test behavior when modules_config.txt is missing"""
        self._create_module('mod_alone')
        # No config file created
        
        # Current implementation returns empty dict if no config
        # Which means no modules are loaded unless auto_install is True (if implemented)
        # Based on my previous implementation, enabled_requested will be empty.
        active = self.engine.discover_modules()
        self.assertEqual(len(active), 0)

    def test_ignore_non_modules(self):
        """Test that folders without manifest.json are ignored"""
        (self.test_dir / 'not_a_module').mkdir()
        self._set_config({'not_a_module': 'Y'})
        
        active = self.engine.discover_modules()
        self.assertNotIn('not_a_module', active)
