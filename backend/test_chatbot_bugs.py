import asyncio
from app.services.chat_service import generate_chat_response
from app.db.chat_repository import create_chat_session, add_message
from motor.motor_asyncio import AsyncIOMotorClient

async def main():
    pass

if __name__ == "__main__":
    asyncio.run(main())
