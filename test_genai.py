import google.generativeai as genai
import os
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv('GEMINI_API_KEY')
print(f"API Key found: {'Yes' if api_key else 'No'}")

if not api_key:
    print("Please set GEMINI_API_KEY in .env")
    exit(1)

genai.configure(api_key=api_key)

model_name = 'gemini-2.0-flash'
print(f"Testing model: {model_name}")

try:
    model = genai.GenerativeModel(model_name)
    response = model.generate_content("Say 'Hello, API is working!'")
    print("Success!")
    print("Response:", response.text)
except Exception as e:
    print("Error occurred:")
    print(e)
