from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.admin.widgets import FilteredSelectMultiple
from django.contrib.auth.models import Group
from .models import User, Permission

class UserFullCreationForm(UserCreationForm):
    # Field to enforce single group selection
    groups = forms.ModelChoiceField(
        queryset=Group.objects.all(),
        widget=forms.Select,
        required=False,
        label="Group (Single Assignment)",
        help_text="Select a group to auto-populate permissions. (Only one group allowed)"
    )

    class Meta(UserCreationForm.Meta):
        model = User
        # Include all relevant fields. 
        # Note: password fields are already in UserCreationForm.Meta.fields
        fields = ('username', 'employee_id', 'email', 'is_staff', 'is_active', 'groups', 'user_permissions')
        widgets = {
            'user_permissions': FilteredSelectMultiple("permissions", is_stacked=False),
        }

    def clean_groups(self):
        # Convert single group selection to list for ManyToManyField
        group = self.cleaned_data.get('groups')
        if group:
            return [group]
        return []

class PermissionForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from django.apps import apps
        
        # Dynamic resource choices from installed models
        resource_choices = []
        for model in apps.get_models():
            # Use 'app_label.model_name' as the value
            label = model._meta.label_lower 
            verbose = model._meta.verbose_name.title()
            resource_choices.append((label, f"{verbose} ({label})"))
        
        resource_choices.sort(key=lambda x: x[1])
        self.fields['resource'] = forms.ChoiceField(choices=resource_choices, help_text="Select the model resource this permission applies to.")
        
        # Standard + Business Actions
        action_choices = [
            ('view', 'View'),
            ('add', 'Add'),
            ('change', 'Change'),
            ('delete', 'Delete'),
            ('list', 'List'),
            ('export', 'Export'),
            ('import', 'Import'),
            ('approve', 'Approve'),
            ('reject', 'Reject'),
            ('submit', 'Submit'),
            ('cancel', 'Cancel'),
            ('verify', 'Verify'),
            ('print', 'Print'),
            ('email', 'Email'),
        ]
        self.fields['action'] = forms.ChoiceField(choices=action_choices, help_text="Select the action allowed.")

    class Meta:
        model = Permission
        fields = '__all__'
