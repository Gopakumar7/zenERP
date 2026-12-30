from django.views.generic import TemplateView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import admin

class LearningHubView(LoginRequiredMixin, TemplateView):
    template_name = "learning/hub.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Enable the sidebar and provide available apps list for sidebar rendering
        context['is_nav_sidebar_enabled'] = True
        context['available_apps'] = admin.site.get_app_list(self.request)
        return context
