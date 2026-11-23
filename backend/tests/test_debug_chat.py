import pytest
from app.services.chat_service import handle_chat_message

@pytest.mark.anyio
async def test_debug_chat_queries(mongo_db, registered_user, auth_headers):
    user_data, _ = registered_user
    user_id = str(user_data["id"])
    
    print("\n--- TEST 1: Current fixed obligations ---")
    msg1 = "Can you show my current fixed obligations from my transaction data?"
    resp1 = await handle_chat_message(user_id, msg1, None, None)
    print(resp1.get("reply", resp1))
    print("Tools used:", resp1.get("tool_calls_used"))
    
    print("\n--- TEST 2: Max safe loan with overrides ---")
    msg2 = "What's the max safe loan at 10.5% for 3 years at FOIR 40%?"
    resp2 = await handle_chat_message(user_id, msg2, None, None)
    print(resp2.get("reply", resp2))
    print("Tools used:", resp2.get("tool_calls_used"))
    
    assert resp1["reply"] != "An unexpected error occurred. Please try again later."
    assert resp2["reply"] != "An unexpected error occurred. Please try again later."
