from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
import json
import logging

# AI Integration
try:
    from .ai_engine import engine
    from .actions import ACTIONS, extract_entity
except ImportError as e:
    engine = None
    print(f"Warning: chatbot.ai_engine or chatbot.actions not found. Error: {e}")
except Exception as e:
    engine = None
    print(f"Warning: Unexpected error importing AI engine: {e}")

@csrf_exempt
def chat_api(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            query = data.get('query', '').strip()
            
            if not query:
                return JsonResponse({'content': "Please ask a question."})

            if not engine:
                 return JsonResponse({'content': "AI Engine unavailable."})

            # New Agentic Workflow
            response = engine.process_message(query)
            return JsonResponse({'content': response})

        except Exception as e:
            import traceback
            traceback.print_exc()
            return JsonResponse({'error': str(e)}, status=500)
    
    return JsonResponse({'error': 'Invalid request method'}, status=400)
