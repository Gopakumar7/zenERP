from django.shortcuts import render
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group

def index(request):
    return render(request, 'index.html', {})

@login_required
def get_group_permissions(request, group_id):
    """API to return list of permission IDs for a given group."""
    try:
        group = Group.objects.get(pk=group_id)
        # Get permission IDs
        perms = list(group.permissions.values_list('id', flat=True))
        return JsonResponse({'permissions': perms})
    except Group.DoesNotExist:
        return JsonResponse({'permissions': [], 'error': 'Group not found'}, status=404)
