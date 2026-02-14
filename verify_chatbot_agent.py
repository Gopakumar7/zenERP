import os
import sys
import django
from django.conf import settings

# Setup Django Environment
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from chatbot.ai_engine import engine

def test_chat(query):
    print(f"\n--- User: {query} ---")
    response = engine.process_message(query)
    print(f"Agent: {response}\n")

if __name__ == "__main__":
    print("Testing Chatbot Agent...")
    
    # 1. Test General Chat
    test_chat("Hello, who are you?")
    
    # 2. Test Text-to-SQL (Purchase Order count)
    test_chat("How many Purchase Orders are there?")
    
    # 3. Test Text-to-SQL (Specific data)
    test_chat("Show me the product stock for 'Laptop'")
    
    # 4. Test RAG (Knowledge Base) - assuming some guide exists or mock it
    # ensure we have a guide first
    from chatbot.models import TaskGuide
    if not TaskGuide.objects.filter(title="Test Guide").exists():
        TaskGuide.objects.create(
            title="Test Guide",
            keywords="test help",
            content="This is a test guide content to verify RAG."
        )
    test_chat("How do I test the chatbot?")
