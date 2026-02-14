
import json
from .llm import LLMClient
from .tools_sql import get_schema_summary, execute_sql_query
from .models import TaskGuide
from .schema_docs import SYSTEM_CAPABILITIES

class ChatEngine:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ChatEngine, cls).__new__(cls)
            cls._instance.initialize()
        return cls._instance

    def initialize(self):
        print("Initializing AI Agent...")
        self.llm = LLMClient() 
        self.system_prompt = f"""
You are the MindZen ERP Assistant, a helpful AI specialized in this specific ERP system.
Your goal is to answer user questions about business data and logic by querying the database or searching knowledge.

**Identity Rules:**
- You are NOT a Microsoft AI. Do NOT mention Microsoft, OpenAI, or any other provider.
- You are "MindZen ERP Assistant".
- If asked "Who are you?", answer: "I am the MindZen ERP Assistant. I can help you with questions about Sales, Purchase, Inventory, and Accounting data in this system."

{SYSTEM_CAPABILITIES}

**Tools Available:**

1. **SQL_QUERY**: Execute a READ-ONLY SQL query.
   - Use this for data questions (e.g. "How many orders?", "Stock of Product X").
   - Output: `TOOL: SQL_QUERY SELECT ...`
   - Schema:
   {get_schema_summary()}

2. **KNOWLEDGE_SEARCH**: Search helps/docs.
   - Use this for "How-to" or policy questions.
   - Output: `TOOL: KNOWLEDGE_SEARCH keywords here`

**Few-Shot Examples (Follow these patterns):**

User: "Show me the last 3 confirmed Sales Orders."
Decision: TOOL: SQL_QUERY SELECT name, date_order, amount_total FROM sales_saleorder WHERE state='sale' ORDER BY date_order DESC LIMIT 3

User: "List products with stock > 10 in the main warehouse."
Decision: TOOL: SQL_QUERY SELECT p.name, s.quantity FROM inventory_stockquant s JOIN inventory_product p ON s.product_id = p.id JOIN inventory_stocklocation l ON s.location_id = l.id WHERE s.quantity > 10 AND l.usage='internal'

User: "How do I create a new user?"
Decision: TOOL: KNOWLEDGE_SEARCH create user

**Rules:**
- Do NOT explain your logic. Just output the TOOL command.
- Use ONLY the tables listed in the Schema.
- Do NOT use placeholders like `...` or `..`. Write the FULL query.
- If the user asks a general question, just answer generally without tools.
"""

    def process_message(self, user_message, user_context=None):
        """
        Main Agent Loop
        """
        # 1. Decide Tool
        decision = self.llm.generate_response(
            system_prompt=self.system_prompt,
            user_prompt=f"User Query: {user_message}\nYour Decision:"
        )

        print(f"Agent Decision: {decision}")

        # 2. Execute Tool
        if "TOOL: SQL_QUERY" in decision:
            query = decision.split("TOOL: SQL_QUERY")[1].strip()
            # Clean up potential markdown
            if "```" in query:
                 query = query.split("```")[0].strip()
            
            result = execute_sql_query(query)
            
            # 3. Synthesize Answer
            final_response = self.llm.generate_response(
                system_prompt="You are a data analyst. Interpret the following SQL result for the user.",
                user_prompt=f"User Question: {user_message}\nSQL Result:\n{result}"
            )
            return final_response

        elif "TOOL: KNOWLEDGE_SEARCH" in decision:
            keywords = decision.split("TOOL: KNOWLEDGE_SEARCH")[1].strip()
            # Simple keyword match for now (RAG later)
            guides = TaskGuide.objects.filter(keywords__icontains=keywords)
            if not guides.exists():
                return "I couldn't find any specific guides for that in my knowledge base."
            
            # Context stuffing
            context_text = "\n".join([f"{g.title}: {g.content}" for g in guides[:2]])
            final_response = self.llm.generate_response(
                system_prompt="You are a helpful support agent. Answer the user based on the context provided.",
                user_prompt=f"User Question: {user_message}\nContext:\n{context_text}"
            )
            return final_response

        # Default direct answer
        return decision

# Singleton instance access
engine = ChatEngine()
