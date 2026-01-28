import os
import json
import logging
from pathlib import Path
from typing import List

logger = logging.getLogger(__name__)

class Engine:
    """
    Dynamic Module Engine for Django.
    Discovers apps with 'manifest.json' and registers them.
    """
    def __init__(self, base_dir=None):
        if base_dir:
            self.base_dir = Path(base_dir)
        else:
            # Default to parent of 'core' (src)
            self.base_dir = Path(__file__).resolve().parent.parent
            
        self.active_modules = []
        
    def discover_modules(self) -> List[str]:
        """Scan src directory for modules with manifest.json"""
        discovered = []
        
        if not self.base_dir.exists():
            print(f"Engine Warning: Base dir {self.base_dir} does not exist.")
            return []
            
        # Scan immediate subdirectories
        for item in os.listdir(self.base_dir):
            app_path = self.base_dir / item
            manifest_path = app_path / 'manifest.json'
            
            if app_path.is_dir() and manifest_path.exists():
                try:
                    with open(manifest_path, 'r') as f:
                        manifest = json.load(f)
                        
                    # Valid module
                    module_name = manifest.get('name', item)
                    
                    # Store found module
                    discovered.append(module_name)
                    print(f"Engine: Discovered module '{module_name}'")
                    
                except Exception as e:
                    print(f"Engine Error loading {item}: {e}")
        
        self.active_modules = discovered
        return discovered

    def get_django_apps(self) -> List[str]:
        """Return list of apps for INSTALLED_APPS"""
        # We assume the module folder name IS the app name in python path
        # e.g. 'inventory' -> 'inventory'
        # To be more specific, we could try to find 'apps.py' and Config class
        
        if not self.active_modules:
            self.discover_modules()
            
        return self.active_modules
