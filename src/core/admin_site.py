from django.contrib import admin
from django.apps import apps
from django.urls import reverse

class MindZenAdminSite(admin.AdminSite):
    site_header = "MindZen ERP"
    site_title = "MindZen Portal"
    index_title = "Modules"
    login_template = 'admin/mindzen_login.html'
    
    def get_app_list(self, request, app_label=None):
        """
        Return a sorted list of all the installed apps that have been
        registered in this site.
        """
        app_list = super().get_app_list(request, app_label)
        
        # Define Priority (Lower index = Higher priority)
        # Apps not listed here will be sorted alphabetically after these
        app_priority = [
            'sales',
            'purchase',
            'inventory', 
            'van_sales',
            'accounts',
            'finance',
            'reporting',
            'access_control',
            'core',
        ]
        
        def get_priority(app_dict):
            label = app_dict['app_label']
            if label in app_priority:
                return app_priority.index(label)
            return len(app_priority) + 1 # Push to bottom

        # Sort the app list
        app_list.sort(key=get_priority)
        
        return app_list
