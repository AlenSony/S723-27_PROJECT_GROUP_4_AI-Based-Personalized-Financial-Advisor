import requests

descs = [
    'WDL TFR UPI/DR/609167707211/LOIS ROS/FDRL/loisrose20/UPI 0097692162094 AT 13407 THIRUVALLA ROAD MALLAPPALLY',
    'WDL TFR UPI/DR/609170804026/HRITHIK K/UBIN/hrithik253/UPI 0097692162094 AT 13407 THIRUVALLA ROAD MALLAPPALLY',
    'WDL TFR UPI/DR/619912365251/KALYAN S/HDFC/kalyansilk/UPI 0097695162091 AT 13407 THIRUVALLA ROAD MALLAPPALLY',
    'WDL TFR UPI/DR/620690818131/VINOD KU/YESB/q59748448@/UPI 0097695162091 AT 13407 THIRUVALLA ROAD MALLAPPALLY',
    'DEP TFR UPI/CR/620657456376/BINCY S/SBIN/bincysonyt/UPI 0097737162096 AT 13407 THIRUVALLA ROAD MALLAPPALLY'
]

for d in descs:
    prompt = f"""You are a transaction categorizer for Indian bank statements.
Categorize the following transaction description into one of these EXACT categories: 
Food & Delivery, Transport, Shopping, Subscriptions, Rent, Utilities, Healthcare, Investments, Personal Transfer, Salary/Income, Misc.

Rule 1: Look for known businesses (e.g. Swiggy, Zomato, Amazon, Flipkart, Netflix, Uber).
Rule 2: Indian UPI transfers have the format UPI/DR/xxxx/NAME/... or UPI/CR/xxxx/NAME/BANK/VPA_HANDLE. Look at the NAME and VPA_HANDLE.
Rule 3: If the NAME is just a normal person's name or the VPA_HANDLE is just a personal name, it MUST be categorized as "Personal Transfer".
Rule 4: If you are NOT 100% sure the name is a famous business, default to "Personal Transfer".

Description: {d}
Reply ONLY with the exact category name from the list, nothing else."""
    res = requests.post('http://127.0.0.1:11434/api/generate', json={'model': 'llama3.2:latest', 'prompt': prompt, 'stream': False})
    print(f"{d[:30]}... -> {res.json().get('response', '').strip()}")
