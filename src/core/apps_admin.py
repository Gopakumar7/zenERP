from django.contrib.admin.apps import AdminConfig

class MindZenAdminConfig(AdminConfig):
    default_site = 'core.admin_site.MindZenAdminSite'
