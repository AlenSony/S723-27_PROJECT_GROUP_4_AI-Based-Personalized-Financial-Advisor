import asyncio, motor.motor_asyncio
async def main():
    client = motor.motor_asyncio.AsyncIOMotorClient('mongodb://localhost:27017')
    db = client.financial_advisor
    scheme = await db.loan_schemes.find_one({})
    import pprint
    pprint.pprint(scheme)
    
asyncio.run(main())
