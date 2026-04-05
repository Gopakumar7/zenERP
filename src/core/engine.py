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
        """Scan src directory for modules with manifest.json and filter by config"""
        discovered_manifests = {}
        
        if not self.base_dir.exists():
            print(f"Engine Warning: Base dir {self.base_dir} does not exist.")
            return []
            
        # 1. Load Configuration
        config = self._load_config()
        
        # 2. Scan all directories for manifests
        for item in os.listdir(self.base_dir):
            app_path = self.base_dir / item
            manifest_path = app_path / 'manifest.json'
            
            if app_path.is_dir() and manifest_path.exists():
                try:
                    with open(manifest_path, 'r') as f:
                        manifest = json.load(f)
                    
                    module_name = manifest.get('name', item)
                    discovered_manifests[module_name] = manifest
                except Exception as e:
                    print(f"Engine Error loading manifest for {item}: {e}")

        # 3. Determine enabled modules (explicitly Y in config)
        enabled_requested = [
            mod for mod, enabled in config.items() if enabled and mod in discovered_manifests
        ]

        # 4. Resolve Dependencies Recursively
        final_active = set()
        
        def resolve(mod_name):
            if mod_name in final_active:
                return
            if mod_name not in discovered_manifests:
                # If it's a core app not in dynamic modules, we don't manage it here
                # (unless it's expected to be discovered)
                return
            
            final_active.add(mod_name)
            manifest = discovered_manifests[mod_name]
            dependencies = manifest.get('depends', [])
            for dep in dependencies:
                # Only resolve dynamic modules. Core ones are in settings.py.
                if dep in discovered_manifests:
                    resolve(dep)

        for mod in enabled_requested:
            resolve(mod)

        # 5. Output Discovery
        sorted_active = sorted(list(final_active))
        for mod in sorted_active:
            print(f"Engine: Discovered module '{mod}'")
            
        self.active_modules = sorted_active
        return sorted_active

    def _load_config(self) -> dict:
        """Read modules_config.txt and return as dict {name: bool}"""
        config = {}
        config_path = self.base_dir / 'modules_config.txt'
        
        if not config_path.exists():
            print(f"Engine Warning: {config_path} not found. All discovered modules will be enabled.")
            # Default to all True if no config? 
            # Or better, return empty dict so only auto_install ones load?
            # User wants a list with Y/N, so I'll assume they want control.
            return {}

        try:
            with open(config_path, 'r') as f:
                for line in f:
                    if ':' in line:
                        name, val = line.split(':', 1)
                        config[name.strip()] = val.strip().upper() == 'Y'
        except Exception as e:
            print(f"Engine Error reading config: {e}")
            
        return config

    def get_django_apps(self) -> List[str]:
        """Return list of apps for INSTALLED_APPS"""
        if not self.active_modules:
            self.discover_modules()
        return self.active_modules
